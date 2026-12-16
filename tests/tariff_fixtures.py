import random, itertools
from fractions import Fraction as F
from decimal import Decimal
from token_guard.tariff_gate import BUCKETS

def row(p,q,o,r,w,overhead='0',idx=0,terminal=True,outcome='passed'):
    return {'id':p+str(idx),'policy':p,'task':'task','attempt':idx,'tariff':'tariff1','prompt':q,'output':o,'read':r,'write':w,'overhead_usd':overhead,'terminal':terminal,'outcome':outcome}

def contract(b,c,read=('0.2','0.2'),write=('1.5','1.5')):
    rates={'input':('1','1'),'output':('2','2'),'read':read,'write':write}
    return {'tasks':['task'],'baseline':'b','candidate':'c','tariffs':{'tariff1':{'reference':'synthetic-tariff','rates':{k:{'lower':v[0],'upper':v[1]} for k,v in rates.items()}}},'attempts':[b,c],'minimum_savings':'0.01','scope_reference':'synthetic-complete-attempts'}

def buckets(a): return dict(zip(BUCKETS,[a['prompt']-a['read']-a['write'],a['output'],a['read'],a['write']]))

def price_bounds(c): return c['tariffs']['tariff1']['rates']

def true_costs(c,rates):
    out={'b':F(0),'c':F(0)}
    for a in c['attempts']:
        out[a['policy']]+= F(a['overhead_usd'])+sum(F(rates[k])*v/1000000 for k,v in buckets(a).items())
    return out

def oracle(c):
    b=price_bounds(c); vals=[]; cs=[]
    for combo in itertools.product(*[[v['lower'],v['upper']] for v in b.values()]):
        costs=true_costs(c,dict(zip(b,combo))); cs.append(costs); vals.append(F('0.99')*costs['b']-costs['c'])
    return ('conditional_pass' if min(vals)>=0 else 'conditional_fail' if max(vals)<0 else 'uncertain'),min(vals),max(vals),cs

def make_cases():
    rnd=random.Random(211205); cases=[]
    for kind in ('write_guaranteed_loss','read_guaranteed_gain','write_ambiguous','shared_rate_cancels','clean'):
        for i in range(100):
            q=rnd.randrange(80000,120001); o=rnd.randrange(8000,12001); w=q*8//10; reduction=q//10
            if kind=='write_guaranteed_loss':
                c=contract(row('b',q,o,0,0),row('c',q-reduction,o,0,w),write=('1.5','2'))
            elif kind=='read_guaranteed_gain':
                c=contract(row('b',q,o,0,0),row('c',q,o,w,0),read=('0.1','0.3'))
            elif kind=='write_ambiguous':
                c=contract(row('b',q,o,0,0),row('c',q-reduction,o,0,w),write=('0.8','1.5'))
            elif kind=='shared_rate_cancels':
                c=contract(row('b',q,o,0,w),row('c',q-reduction,o,0,w),write=('1','2.5'))
            else:
                c=contract(row('b',q,o,0,0),row('c',q-reduction if i%2==0 else q+reduction,o,0,0))
            cases.append((kind,c))
    for i in range(500):
        def attempt(p):
            q=rnd.randrange(10000,120001); r=rnd.randrange(q+1); w=rnd.randrange(q-r+1)
            return row(p,q,rnd.randrange(100,12001),r,w,str(Decimal(rnd.randrange(100))/10000))
        c=contract(attempt('b'),attempt('c'),read=('0.1','0.9'),write=('1.1','3.1'))
        cases.append(('mixed_random',c))
    return cases
