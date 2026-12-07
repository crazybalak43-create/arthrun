"""Independent terminal oracle. Reads observations and predictions after inference.

Does not import controller.py, share its state reduction, or run as a consumer.
"""
import json,sys
from pathlib import Path


def expected(task,round_index):
    observations=list(task['initial_observations'])
    for r in task['rounds'][:round_index+1]: observations.extend(r['updates'])
    q=task['rounds'][round_index]['query']
    latest=max((p for p in observations if p['product_id']==q['product_id']),
               key=lambda p:p['revision'])
    candidates=[v for v in latest['variants'] if v['available'] and v['color']==q['color']]
    winner=min(candidates,key=lambda v:(v['price_cents'],v['id'])) if candidates else None
    return {'product_id':q['product_id'],'revision':latest['revision'],
            'variant_id':winner['id'] if winner else None,
            'price_cents':winner['price_cents'] if winner else None}


def score(tasks,rows):
    by_id={t['id']:t for t in tasks}
    outcomes=[]
    for r in rows:
        want=expected(by_id[r['task']],r['round'])
        outcomes.append({'task':r['task'],'round':r['round'],'arm':r['arm'],
                         'correct':r.get('answer')==want,'expected':want,
                         'actual':r.get('answer')})
    return outcomes


if __name__=='__main__':
    root=Path(__file__).parent
    rows=[json.loads(s) for s in Path(sys.argv[1]).read_text().splitlines()]
    print(json.dumps(score(json.loads((root/'tasks.json').read_text()),rows),indent=2))
