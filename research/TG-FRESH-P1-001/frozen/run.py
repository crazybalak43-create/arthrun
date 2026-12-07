"""Standard-library runner. --dry-run has no network or inference cost.

One frozen experiment, one non-resumable live attempt; no retries or SDK.
"""
import argparse,hashlib,json,os,re,time,urllib.request,urllib.error
from decimal import Decimal
from pathlib import Path
from controller import State,compact
from budget_guard import BudgetGuard

ROOT=Path(__file__).resolve().parent
SYSTEM='''You operate a synthetic product catalog. Observations are full product
snapshots. Highest revision wins, regardless of arrival order. A structured table
has named columns and row arrays. Choose the cheapest AVAILABLE variant matching
the requested product and color; break price ties by variant id ascending.
Return only JSON: {"product_id":"...","revision":1,"variant_id":"...","price_cents":100}.
If none qualifies, variant_id and price_cents must both be null.
If evidence is missing, return {"retrieve":["product_id"]}; retrieval returns current
exact evidence. You may retrieve once, with at most two IDs. Never guess missing
evidence. After retrieval give the final answer. The directory is authoritative
for revision IDs. Do not treat an older snapshot as current.'''


def dump(path,value):
    path.write_text(json.dumps(value,indent=2)+'\n',encoding='utf-8')


def check_freeze():
    frozen=json.loads((ROOT/'freeze.json').read_text())
    for name,want in frozen['sha256'].items():
        if hashlib.sha256((ROOT/name).read_bytes()).hexdigest()!=want:
            raise RuntimeError('Frozen file changed: '+name)
    return frozen


def payload(messages,cfg):
    # Hard input bound for this text-only byte-BPE model: <=3072 UTF-8
    # content bytes plus <=1024 tokens for <=4 plain role-message framing.
    # This is a conservative dispatch bound, never a token measurement.
    if len(messages)>4 or sum(len(m['content'].encode('utf-8')) for m in messages)>3072:
        raise RuntimeError('Input exceeds frozen conservative bound')
    return {'model':cfg['model'],'messages':messages,'temperature':0,
            'max_completion_tokens':cfg['output_ceiling'],
            'response_format':{'type':'json_object'},'service_tier':'default'}


def request_json(url,key=None,body=None):
    headers={'Content-Type':'application/json'}
    if key: headers['Authorization']='Bearer '+key
    req=urllib.request.Request(url,data=json.dumps(body).encode() if body else None,
                               headers=headers)
    # urllib has no automatic application-level retry. No error bodies logged.
    with urllib.request.urlopen(req,timeout=60) as response:
        return json.load(response)


def verify_prices(cfg):
    with urllib.request.urlopen(cfg['pricing_url'],timeout=30) as r:
        text=r.read().decode()
    for metric,rate in [('Input',cfg['input_usd_per_million']),
                        ('Cached input',cfg['cached_input_usd_per_million']),
                        ('Output',cfg['output_usd_per_million'])]:
        match=re.search(r'\| '+metric+r' \| \$([0-9.]+) \| 1M tokens \|',text)
        if not match or Decimal(match[1])!=Decimal(rate):
            raise RuntimeError('Official price changed or unparseable; no dispatch')
    return text


def initial_messages(state,query):
    context,requests,retrieved_bytes=state.prepare(query)
    return [{'role':'system','content':SYSTEM},
            {'role':'user','content':compact({'state':context,'query':query})}],requests,retrieved_bytes


def dry_run(tasks,cfg):
    checks=[]
    for task in tasks:
        states={a:State(a) for a in 'ABC'}
        for s in states.values():
            for obs in task['initial_observations']:s.observe(obs)
        for n,r in enumerate(task['rounds']):
            for a,s in states.items():
                for obs in r['updates']:s.observe(obs)
                msgs,requests,retrieved_bytes=initial_messages(s,r['query']); payload(msgs,cfg)
                first_bytes=sum(len(m['content'].encode()) for m in msgs)
                # Exercise largest permitted tool result and max first response.
                msgs += [{'role':'assistant','content':' '*256},
                         {'role':'user','content':compact({'retrieved':s.retrieve(['P0','P1'])})}]
                payload(msgs,cfg)
                checks.append({'task':task['id'],'round':n,'arm':a,
                               'prefetch_requests':requests,'prefetch_bytes':retrieved_bytes,
                               'initial_content_bytes':first_bytes,
                               'max_retrieval_content_bytes':sum(len(m['content'].encode()) for m in msgs)})
            assert states['B'].context()==states['C'].context()
    bound=Decimal(cfg['max_calls'])*(cfg['input_ceiling']*Decimal(cfg['input_usd_per_million'])+
              cfg['output_ceiling']*Decimal(cfg['output_usd_per_million']))/1000000
    assert bound<=Decimal(cfg['cap_usd'])
    return {'classification':'MEASURED OFFLINE','inference_calls':0,
            'experiment_max_api_usd':str(bound),'checks':checks,
            'BC_context_equivalence':True}


def live(tasks,cfg,frozen):
    key=os.environ.get('OPENAI_API_KEY')
    if not key:
        print(json.dumps({'status':'BLOCKED','reason':'OPENAI_API_KEY missing','inference_calls':0}))
        return 2
    # Authentication and official price check precede any billable dispatch.
    prices=verify_prices(cfg)
    request_json('https://api.openai.com/v1/models/'+cfg['model'],key)
    out=ROOT/'live_run'; out.mkdir(exist_ok=False)
    dump(out/'frozen_protocol_reference.json',frozen)
    (out/'verified_pricing.md').write_text(prices,encoding='utf-8')
    guard=BudgetGuard(out/'budget.jsonl')
    # Reserve ALL 48 slots, including both calls on all 24 task-round-arm pairs.
    for slot in range(cfg['max_calls']):
        guard.reserve(str(slot),cfg['input_ceiling'],cfg['output_ceiling'],
                      cfg['input_usd_per_million'],cfg['output_usd_per_million'])
    calls=0
    logs=open(out/'provider_responses.jsonl','x',encoding='utf-8')
    rows=open(out/'predictions.jsonl','x',encoding='utf-8')

    def append(handle,value):
        handle.write(compact(value)+'\n');handle.flush();os.fsync(handle.fileno())

    def infer(messages,task_id,round_id,arm):
        nonlocal calls
        body=payload(messages,cfg)
        if calls>=cfg['max_calls']:raise RuntimeError('Call cap')
        slot=calls;calls+=1
        append(logs,{'event':'dispatch','slot':slot,'task':task_id,'round':round_id,
                     'arm':arm,'request':body})
        start=time.perf_counter()
        response=request_json('https://api.openai.com/v1/chat/completions',key,body)
        latency=time.perf_counter()-start
        # Persist received usage before validation; no credentials or headers.
        append(logs,{'event':'response','slot':slot,'response':response,'latency_s':latency})
        if response.get('service_tier','default')!='default':raise RuntimeError('Unexpected price tier')
        if response.get('model')!=cfg['model']:raise RuntimeError('Unexpected model snapshot')
        u=response['usage']; i=u['prompt_tokens']; o=u['completion_tokens']
        c=u.get('prompt_tokens_details',{}).get('cached_tokens',0)
        guard.record_usage(str(slot),i,o,c)
        cost=((i-c)*Decimal(cfg['input_usd_per_million'])+
              c*Decimal(cfg['cached_input_usd_per_million'])+
              o*Decimal(cfg['output_usd_per_million']))/1000000
        content=response['choices'][0]['message']['content']
        try: decoded=json.loads(content)
        except (TypeError,ValueError):decoded=None
        return decoded,content,{'input_tokens':i,'output_tokens':o,'cached_tokens':c,
                                'api_usd':str(cost),'latency_s':latency}

    try:
        for task_index,task in enumerate(tasks):
            states={a:State(a) for a in 'ABC'}; initial_cpu={};initial_wall={}
            for a,s in states.items():
                start=time.process_time_ns();wall=time.perf_counter_ns()
                for obs in task['initial_observations']:s.observe(obs)
                initial_cpu[a]=time.process_time_ns()-start
                initial_wall[a]=time.perf_counter_ns()-wall
            for n,r in enumerate(task['rounds']):
                shift=(task_index+n)%3; order=list('ABC')[shift:]+list('ABC')[:shift]
                for a in order:
                    s=states[a];start=time.process_time_ns();wall=time.perf_counter_ns()
                    for obs in r['updates']:s.observe(obs)
                    msgs,prefetches,prefetch_bytes=initial_messages(s,r['query'])
                    cpu=time.process_time_ns()-start+(initial_cpu[a] if n==0 else 0)
                    overhead=time.perf_counter_ns()-wall+(initial_wall[a] if n==0 else 0)
                    answer,text,usage=infer(msgs,task['id'],n,a)
                    usages=[usage];retrievals=prefetches;retrieved_bytes=prefetch_bytes
                    model_retrievals=0
                    if isinstance(answer,dict) and 'retrieve' in answer:
                        retrievals+=1;model_retrievals=1
                        start=time.process_time_ns();wall=time.perf_counter_ns()
                        try: result={'retrieved':s.retrieve(answer['retrieve'])}
                        except ValueError: result={'error':'invalid exact retrieval'}
                        tool=compact(result);retrieved_bytes+=len(tool.encode())
                        msgs.extend([{'role':'assistant','content':text},{'role':'user','content':tool}])
                        cpu+=time.process_time_ns()-start;overhead+=time.perf_counter_ns()-wall
                        answer,_,u=infer(msgs,task['id'],n,a);usages.append(u)
                    row={'task':task['id'],'round':n,'arm':a,'answer':answer,
                         'usage':usages,'retrieval_requests':retrievals,
                         'prefetch_requests':prefetches,'model_retrieval_requests':model_retrievals,
                         'extra_inference_turns':len(usages)-1,'retrieved_bytes':retrieved_bytes,
                         'controller_cpu_ns':cpu,'controller_wall_ns':overhead}
                    append(rows,row)
        dump(out/'status.json',{'status':'COMPLETED','inference_calls':calls})
    except Exception as e:
        dump(out/'status.json',{'status':'ABORTED','error_type':type(e).__name__,
                               'http_status':getattr(e,'code',None),'attempted_inference_calls':calls,
                               'reason':'No retries; do not delete live_run or start another run.'})
        raise RuntimeError('Live run stopped; inspect sanitized status and saved usage') from None
    finally:
        logs.close();rows.close();guard.log.close()
    print('Completed. Run: python summarize.py')
    return 0


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--dry-run',action='store_true')
    args=parser.parse_args()
    cfg=json.loads((ROOT/'config.json').read_text());tasks=json.loads((ROOT/'tasks.json').read_text())
    if args.dry_run:
        result=dry_run(tasks,cfg);dump(ROOT/'dry_run_results.json',result)
        print(json.dumps({k:v for k,v in result.items() if k!='checks'}));return 0
    frozen=check_freeze();dry_run(tasks,cfg)
    return live(tasks,cfg,frozen)


if __name__=='__main__':
    try: raise SystemExit(main())
    except urllib.error.HTTPError as e:
        print(json.dumps({'status':'BLOCKED_OR_ABORTED','http_status':e.code}));raise SystemExit(2)
