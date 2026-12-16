"""Exact flat-text tariff uncertainty assurance, no dispatch or authenticated evidence.
A tariff revision binds one common unknown rate across ALL its attempts, rather
than independently choosing a different price for each policy. USD per million.
"""
from collections import defaultdict
from copy import deepcopy
from decimal import Decimal
from .core import Invalid, exact, identity, count, money, decimal_context, fingerprint

BUCKETS = ('input','output','read','write')

def amount(value):
    # JSON fingerprint is defined on exact decimal strings or integer amounts.
    if type(value) not in (str,int): raise Invalid('amount must be decimal string or integer')
    return money(value)

@decimal_context
def tariff_compare(contract):
    c = deepcopy(contract)
    exact(c, {'tasks','baseline','candidate','tariffs','attempts','minimum_savings','scope_reference'})
    identity(c['scope_reference'])
    baseline, candidate = identity(c['baseline']), identity(c['candidate'])
    if baseline == candidate: raise Invalid('distinct policies required')
    tasks = c['tasks']
    if not isinstance(tasks,list) or not tasks or len(tasks)>100000: raise Invalid('task inventory required')
    for t in tasks: identity(t)
    if len(set(tasks))!=len(tasks): raise Invalid('duplicate task')
    target=amount(c['minimum_savings'])
    if target>=1: raise Invalid('target must be below one')
    if not isinstance(c['tariffs'],dict) or not c['tariffs']: raise Invalid('tariff inventory required')
    rates={}
    for rev,tariff in c['tariffs'].items():
        identity(rev); exact(tariff,{'reference','rates'}); identity(tariff['reference']); exact(tariff['rates'],set(BUCKETS))
        for k,r in tariff['rates'].items():
            exact(r,{'lower','upper'}); lo,hi=amount(r['lower']),amount(r['upper'])
            if hi<lo: raise Invalid('reversed tariff interval')
            rates[rev,k]=(lo,hi)
    totals={p:defaultdict(int) for p in (baseline,candidate)}
    fixed={p:Decimal(0) for p in totals}; groups=defaultdict(list); seen=set(); taskset=set(tasks)
    attempts=c['attempts']
    if not isinstance(attempts,list) or not attempts or len(attempts)>1000000: raise Invalid('attempt inventory required')
    for a in attempts:
        exact(a,{'id','policy','task','attempt','tariff','prompt','output','read','write','overhead_usd','terminal','outcome'})
        i,p,t,rev=(identity(a[k]) for k in ('id','policy','task','tariff'))
        if i in seen or p not in totals or t not in taskset or rev not in c['tariffs']: raise Invalid('invalid attempt identity or scope')
        seen.add(i); n=count(a['attempt']); q,o,r,w=(count(a[k]) for k in ('prompt','output','read','write'))
        if r+w>q: raise Invalid('cache buckets exceed inclusive prompt')
        if type(a['terminal']) is not bool or a['outcome'] not in ('passed','failed','incomplete') or (not a['terminal'] and a['outcome']!='incomplete'):
            raise Invalid('invalid outcome')
        fixed[p]+=amount(a['overhead_usd'])
        for k,v in zip(BUCKETS,(q-r-w,o,r,w)): totals[p][rev,k]+=v
        groups[p,t].append((n,a['terminal'],a['outcome']))
    quality={}
    for p in totals:
        for t in tasks:
            rows=sorted(groups[p,t]);
            if not rows or [x[0] for x in rows]!=list(range(len(rows))) or any(x[1] for x in rows[:-1]) or not rows[-1][1] or rows[-1][2]=='incomplete':
                raise Invalid('missing attempt or invalid terminal sequence')
            quality[p,t]=rows[-1][2]
    scale=Decimal(1000000)
    intervals={p:[fixed[p],fixed[p]] for p in totals}
    m0=(1-target)*fixed[baseline]-fixed[candidate]
    s0=fixed[baseline]-fixed[candidate]
    margin=[m0,m0]; saving=[s0,s0]
    for k,(lo,hi) in rates.items():
        b,d=totals[baseline][k],totals[candidate][k]
        for p in totals:
            intervals[p][0]+=totals[p][k]*lo/scale; intervals[p][1]+=totals[p][k]*hi/scale
        for result,coeff in ((margin,(1-target)*b-d),(saving,b-d)):
            x,y=coeff*lo/scale,coeff*hi/scale
            result[0]+=min(x,y); result[1]+=max(x,y)
    if any(quality[baseline,t]!=quality[candidate,t] for t in tasks): status='quality_blocked'
    elif intervals[baseline][0]<=0: status='baseline_lower_zero'
    elif margin[0]>=0: status='conditional_pass'
    elif margin[1]<0: status='conditional_fail'
    else: status='uncertain'
    # Numeric strings avoid float rounding and distinguish interval from settlement.
    return {'status':status,'contract_sha256':fingerprint(c),'cost_intervals_usd':{p:list(map(str,v)) for p,v in intervals.items()},
            'net_savings_interval_usd':list(map(str,saving)),'threshold_margin_interval_usd':list(map(str,margin)),
            'attempts':len(attempts),'tasks':len(tasks),'uncertain_rates':sum(lo!=hi for lo,hi in rates.values()),
            'scope':'conditional on caller-attested complete attempts, matched outcomes, fixed overhead, nonoverlapping text buckets and shared tariff identity; no invoice, causal savings, dispatch or statistical quality claim'}


def main():
    import argparse,json
    from pathlib import Path
    from .native_bridge import decode, MAX_BYTES
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('contract'); a=p.parse_args()
    try:
        with open(a.contract,'rb') as f: raw=f.read(MAX_BYTES+1)
        if len(raw)>MAX_BYTES: raise Invalid('input size limit exceeded')
        result=tariff_compare(decode(raw))
    except (Invalid,ValueError,TypeError,KeyError,OSError,RecursionError):
        print(json.dumps({'status':'invalid_evidence'})); return 2
    print(json.dumps(result,indent=2)); return 0
if __name__=='__main__': raise SystemExit(main())
