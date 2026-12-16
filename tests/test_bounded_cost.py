import itertools, random, unittest
from dataclasses import replace
from decimal import Decimal
from token_guard.core import Event, Usage, Price, Invalid, fingerprint
from token_guard.evaluate import compare
from token_guard.bounded_cost import bounded_compare

D=Decimal

def fixture(bl='0',bh='0',cl='0',ch='0',bp=100,cp=80):
    m=dict(schema=1,workflow='w',dataset_revision='d',verifier='v',execution_revision='e',tasks={'t':'a'*64},policies={k:dict(revision='r',description=k) for k in ('base','new')},synthetic=True)
    p=Price('m','r','1000','0','1000')
    events=[];bounds={}
    for k,n,lo,hi in [('base',bp,bl,bh),('new',cp,cl,ch)]:
        u=Usage(n,0,0)
        events.append(Event(k,fingerprint(m),'w',k,'t',0,'m',u,'modeled_replay','modeled_replay','r',str(p.cost(u)),dict(verification=None,human='0',tools='0',infrastructure='0'),'passed','v',True,True))
        bounds[k]={'verification':dict(lower=str(lo),upper=str(hi),reference='synthetic-bound')}
    return m,events,{('m','r'):p},bounds

def run(x, threshold='0.01'):
    return bounded_compare(*x,'base','new',threshold)

class Tests(unittest.TestCase):
    def test_clear_pass(self): self.assertEqual(run(fixture('0.01','0.02','0','0.01'))['status'],'conditional_pass')
    def test_reversal(self): self.assertEqual(run(fixture('0','0.01','0.04','0.05'))['status'],'conditional_fail')
    def test_uncertain(self): self.assertEqual(run(fixture('0','0.02','0','0.05'))['status'],'uncertain')
    def test_exact_threshold(self): self.assertEqual(run(fixture(bp=100,cp=99))['status'],'conditional_pass')
    def test_zero_baseline(self): self.assertEqual(run(fixture(bp=0,cp=0))['status'],'baseline_lower_zero')
    def test_quality(self):
        x=fixture();x[1][1]=replace(x[1][1],verification='failed');self.assertEqual(run(x)['status'],'quality_blocked')
    def test_equal_aggregate_unequal_tasks(self):
        x=fixture(); m,events,prices,bounds=x; m["tasks"]["t2"]="b"*64
        events[:]=[replace(e,manifest_sha256=fingerprint(m),verification="passed" if e.policy=="base" else "failed") for e in events]
        for e in list(events):
            events.append(replace(e,event_id=e.event_id+"2",task="t2",verification="failed" if e.policy=="base" else "passed"));bounds[e.event_id+"2"]=bounds[e.event_id]
        self.assertEqual(run(x)["status"],"quality_blocked")
    def test_missing_bounds(self):
        x=fixture();del x[3]['new'];self.assertRaises(Invalid,run,x)
    def test_extra_bounds(self):
        x=fixture();x[3]['extra']=x[3]['new'];self.assertRaises(Invalid,run,x)
    def test_reversed_bounds(self): self.assertRaises(Invalid,run,fixture('1','0'))
    def test_bad_cost(self):
        x=fixture();x[1][1]=replace(x[1][1],provider_cost='0');self.assertRaises(Invalid,run,x)
    def test_missing_task(self):
        x=fixture();x[1].pop();del x[3]['new'];self.assertRaises(Invalid,run,x)
    def test_missing_retry(self):
        x=fixture();x[1][1]=replace(x[1][1],attempt=1);self.assertRaises(Invalid,run,x)
    def test_duplicate(self):
        x=fixture();x[1].append(x[1][1]);self.assertRaises(Invalid,run,x)
    def test_no_dispatch(self): self.assertFalse(run(fixture())['action_taken'])
    def test_known_cost_cannot_override(self):
        x=fixture();x[1][1]=replace(x[1][1],overhead=dict(x[1][1].overhead,verification='0'));self.assertRaises(Invalid,run,x)
    def test_exact_cost_parity(self):
        x=fixture('0.01','0.01','0.02','0.02');r=run(x)
        rows=[replace(e,overhead=dict(e.overhead,verification=x[3][e.event_id]['verification']['lower'])) for e in x[1]]
        p=compare(x[0],rows,x[2])['policies'];self.assertEqual(D(r['candidate_cost_interval_usd'][0]),D(p['new']['fully_loaded_usd']))
    def test_two_retries(self):
        x=fixture();e=x[1][1];x[1][1]=replace(e,terminal=False,verification='incomplete');x[1].append(replace(e,event_id='retry',attempt=1));x[3]['retry']=x[3]['new'];self.assertEqual(run(x)['status'],'conditional_fail')
    def test_randomized_endpoint_oracle(self):
        rng=random.Random(129)
        for _ in range(300):
            a,b=sorted([rng.randrange(0,101),rng.randrange(0,101)]);c,d=sorted([rng.randrange(0,101),rng.randrange(0,101)])
            bp,cp=rng.randrange(1,201),rng.randrange(1,201)
            x=fixture(D(a)/1000,D(b)/1000,D(c)/1000,D(d)/1000,bp,cp)
            verdicts=[(cp+j)*100 <= (bp+i)*99 for i,j in itertools.product((a,b),(c,d))]
            expected='conditional_pass' if all(verdicts) else 'conditional_fail' if not any(verdicts) else 'uncertain'
            self.assertEqual(run(x)['status'],expected)

if __name__=='__main__': unittest.main()
