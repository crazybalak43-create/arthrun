"""Exercise installed commands outside the checkout using invented source fixtures."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from token_guard import __version__
from token_guard.correlation import ATTESTATION


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source',type=Path,required=True)
    args=parser.parse_args()
    source=args.source.resolve()
    bins=Path(sys.executable).parent
    suffix='.exe' if os.name=='nt' else ''
    env=dict(os.environ);env.pop('PYTHONPATH',None)
    executed=[]
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        def call(command,*arguments,expected=0):
            proc=subprocess.run([str(bins/(command+suffix)),*map(str,arguments)],cwd=root,env=env,capture_output=True,text=True)
            assert proc.returncode==expected,(command,proc.returncode,proc.stderr,proc.stdout)
            executed.append(dict(command=command,operation=str(arguments[0]) if arguments else 'default',exit=proc.returncode))
            return json.loads(proc.stdout) if proc.stdout.strip().startswith('{') else None
        call('token-guard','--output','legacy-demo')
        call('arthrun','demo','--output','unified-demo')
        call('arthrun','quickstart','--output','starter')
        sample=call('arthrun','review','--folder','starter','--json',expected=3)
        assert sample['starter_example'] is True and sample['status']=='conditional_fail'
        call('arthrun','quickstart','--output','starter',expected=2)
        call('arthrun','review','--folder','missing',expected=2)
        call('token-guard','--readiness',source/'examples/readiness.json')
        call('arthrun-import-langfuse','--observations',source/'examples/langfuse/observations.jsonl','--scores',source/'examples/langfuse/scores.jsonl',
             '--mapping',source/'examples/langfuse/mapping.json','--out','bundle.json')
        examples=source/'examples/assurance'
        call('arthrun','quality',examples/'quality-bundle.json',examples/'quality-sidecar.json')
        call('arthrun','assess','--gateway',examples/'gateway.jsonl','--observations',examples/'observations.jsonl','--contract',examples/'contract.json',expected=3)
        contract=json.loads((examples/'contract.json').read_text())
        template=json.loads(json.dumps(contract));inv=template['native'].pop('inventory');ev=template.pop('attempt_evidence')
        aliases={}
        for item in inv:aliases[item['provider'],item['model'],item['revision']]={k:item[k] for k in ('provider','model','revision','gateway_model','langfuse_model')}
        binding=dict(reference='invented-install-check',attestation=ATTESTATION,gateway_path=['metadata','arthrun_attempt'],
                     observation_path=['metadata','arthrun_attempt'],model_aliases=list(aliases.values()))
        def save(name,value):
            (root/name).write_text(json.dumps(value));return name
        save('template.json',template);save('binding.json',binding)
        call('arthrun','capture','create','--db','capture.db','--template','template.json','--binding','binding.json')
        g=[json.loads(x) for x in (examples/'gateway.jsonl').read_text().splitlines()]
        t=[json.loads(x) for x in (examples/'observations.jsonl').read_text().splitlines()]
        for item,e in zip(inv,ev):
            start=dict(physical={k:item[k] for k in ('attempt','provider','account','model','revision','trace_id')},
                       evidence={k:e[k] for k in ('policy','task','attempt','runtime_sha256','label_revision','verifier')})
            gid=next(x for x in g if x['id']==item['gateway_id']);tid=next(x for x in t if x['id']==item['observation_id'])
            gid.setdefault('metadata',{})['arthrun_attempt']=item['attempt'];tid.setdefault('metadata',{})['arthrun_attempt']=item['attempt']
            finish={k:item[k] for k in ('request','zero_cost_verified')}|{k:e[k] for k in ('overhead','terminal','outcome')}|{'gateway_status':gid['status']}
            call('arthrun','capture','begin','--db','capture.db','--record',save('start.json',start))
            call('arthrun','capture','finish','--db','capture.db','--attempt',item['attempt'],'--record',save('finish.json',finish))
        (root/'g.jsonl').write_text(''.join(json.dumps(x)+'\n' for x in g));(root/'t.jsonl').write_text(''.join(json.dumps(x)+'\n' for x in t))
        seal=call('arthrun','capture','seal','--db','capture.db')['sealed_sha256']
        call('arthrun','capture','assess','--db','capture.db','--gateway','g.jsonl','--observations','t.jsonl','--expected-seal',seal,expected=3)
        call('arthrun','capture','assess','--db','capture.db','--gateway','g.jsonl','--observations','t.jsonl','--expected-seal','0'*64,expected=2)
        for command in ('reconcile','assess','capture','quality','bounds','tariffs','trace-cost'):
            call('arthrun',command,'--help')
    print(json.dumps(dict(version=__version__,outside_checkout=True,commands=executed),indent=2))


if __name__=='__main__':main()
