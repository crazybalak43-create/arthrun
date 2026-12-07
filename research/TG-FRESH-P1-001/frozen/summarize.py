"""Post-execution verifier/report, never imported by the inference runner."""
import json
from decimal import Decimal
from pathlib import Path
from verify import score

root=Path(__file__).parent
cfg=json.loads((root/'config.json').read_text())
run=root/'live_run'
if not (run/'predictions.jsonl').exists():
    raise SystemExit('No live predictions available; no model outcomes to report.')
rows=[json.loads(x) for x in (run/'predictions.jsonl').read_text().splitlines()]
tasks=json.loads((root/'tasks.json').read_text())
outcomes=score(tasks,rows)
by_key={(o['task'],o['round'],o['arm']):o for o in outcomes}
totals={}
for arm in 'ABC':
    chosen=[r for r in rows if r['arm']==arm]
    usage=[u for r in chosen for u in r['usage']]
    api=sum((Decimal(u['api_usd']) for u in usage),Decimal(0))
    cpu_ns=sum(r['controller_cpu_ns'] for r in chosen)
    cpu_model=Decimal(cpu_ns)/Decimal(3600000000000)*Decimal(cfg['cpu_usd_per_hour_assumption'])
    totals[arm]={'completed_checkpoints':len(chosen),
      'correct_checkpoints':sum(o['correct'] for o in outcomes if o['arm']==arm),
      'input_tokens':sum(u['input_tokens'] for u in usage),
      'output_tokens':sum(u['output_tokens'] for u in usage),
      'cached_tokens':sum(u['cached_tokens'] for u in usage),
      'inference_calls':len(usage),'api_usd_from_provider_usage':str(api),
      'retrieval_requests':sum(r['retrieval_requests'] for r in chosen),
      'prefetch_requests':sum(r['prefetch_requests'] for r in chosen),
      'model_retrieval_requests':sum(r['model_retrieval_requests'] for r in chosen),
      'extra_inference_turns':sum(r['extra_inference_turns'] for r in chosen),
      'controller_cpu_ns':cpu_ns,
      'controller_wall_ns':sum(r['controller_wall_ns'] for r in chosen),
      'modeled_controller_usd':str(cpu_model),
      'api_plus_modeled_cpu_usd':str(api+cpu_model)}
paired=[]
for task in tasks:
    record={'task':task['id'],'kind':task['kind'],'arms':{}}
    for arm in 'ABC':
        subset=[r for r in rows if r['task']==task['id'] and r['arm']==arm]
        record['arms'][arm]={'complete':len(subset)==2,
          'terminal_correct':all(by_key[(task['id'],n,arm)]['correct'] for n in range(2))
              if len(subset)==2 else None,
          'api_usd':str(sum((Decimal(u['api_usd']) for r in subset for u in r['usage']),Decimal(0))),
          'retrieval_requests':sum(r['retrieval_requests'] for r in subset)}
    paired.append(record)
regressions=[]
for o in outcomes:
    base=by_key.get((o['task'],o['round'],'B'))
    if o['arm']=='C' and base and base['correct'] and not o['correct']:
        regressions.append({'task':o['task'],'round':o['round']})
complete=len(rows)==24
quality=complete and all(o['correct'] for o in outcomes)
b=Decimal(totals['B']['api_plus_modeled_cpu_usd']);c=Decimal(totals['C']['api_plus_modeled_cpu_usd'])
advantage=str((b-c)/b*100) if complete and quality and b>0 else None
# Reconcile ALL received provider usage, including calls after which a run aborted.
responses=[]
if (run/'provider_responses.jsonl').exists():
    responses=[json.loads(x) for x in (run/'provider_responses.jsonl').read_text().splitlines()]
received=[e['response'] for e in responses if e['event']=='response']
received_cost=Decimal(0); missing_usage=False
for response in received:
    try:
        u=response['usage'];cached=u.get('prompt_tokens_details',{}).get('cached_tokens',0)
        received_cost+=((u['prompt_tokens']-cached)*Decimal(cfg['input_usd_per_million'])+
                        cached*Decimal(cfg['cached_input_usd_per_million'])+
                        u['completion_tokens']*Decimal(cfg['output_usd_per_million']))/1000000
    except (KeyError,TypeError):missing_usage=True
result={'classification':'MEASURED LIVE' if received else 'NOT EXECUTED',
 'validation_classification':'INCONCLUSIVE' if quality else ('FAIL_PILOT_QUALITY' if complete else 'INCOMPLETE'),
 'complete':complete,'strict_all_checkpoint_quality_pass':quality,
 'totals':totals,'paired_task_outcomes':paired,'checkpoint_outcomes':outcomes,
 'C_regressions_against_B':regressions,
 'descriptive_B_to_C_percent_api_plus_assumed_cpu':advantage,
 'received_response_api_usd':str(received_cost),
 'unreconciled_dispatches':sum(e['event']=='dispatch' for e in responses)-len(received),
 'missing_usage':missing_usage,
 'limitations':['Four constructed task trajectories; no statistical validation of 1% advantage.',
 'B and C retention rules are algebraically equivalent; differences are sampling or timing noise.',
 'TG is a fresh specified prototype, not historical implementation confirmation.',
 'CPU rate is assumed; storage, network, labor and error business losses are not monetized.',
 'No fully loaded economic or commercial defensibility claim is supported.',
 'Usage-derived API prices are not a provider invoice.']}
(run/'summary.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
