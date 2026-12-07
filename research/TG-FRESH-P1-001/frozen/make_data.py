"""Generate new synthetic observations only. No answer key is generated."""
import json
from pathlib import Path


def product(pid, rev, shift=0):
    return {'product_id': pid, 'revision': rev, 'variants': [
        {'id': pid+'-red-S', 'color':'red', 'size':'S', 'price_cents':1100+shift, 'available':True},
        {'id': pid+'-red-M', 'color':'red', 'size':'M', 'price_cents':1300+shift, 'available':True},
        {'id': pid+'-blue-S', 'color':'blue', 'size':'S', 'price_cents':900+shift, 'available':True}]}


def build():
    tasks=[]
    for i,kind in enumerate(['availability','price','deletion','stale_revision']):
        a=product('P0',1,100*i); b=product('P1',1,200*i)
        new=product('P1' if i%2==0 else 'P0',2,50+100*i)
        if kind=='availability': new['variants'][0]['available']=False
        if kind=='price': new['variants'][1]['price_cents']=650
        if kind=='deletion': new['variants']=[v for v in new['variants'] if v['color']!='red']
        updates=[new]
        if kind=='stale_revision': updates.append(product('P0',1,-500))
        tasks.append({'id':'fresh-'+str(i+1),'kind':kind,
          'initial_observations':[a,b],
          'rounds':[{'updates':[], 'query':{'product_id':'P0','color':'red'}},
                    {'updates':updates,'query':{'product_id':new['product_id'],'color':'red'}}]})
    return tasks


if __name__=='__main__':
    Path(__file__).with_name('tasks.json').write_text(json.dumps(build(),indent=2)+'\n')
