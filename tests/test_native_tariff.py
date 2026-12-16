import copy, json, os, random, subprocess, sys, tempfile, unittest
from decimal import Decimal as D
from fractions import Fraction as F
from itertools import product
from pathlib import Path
from token_guard.core import Invalid
from token_guard.native_bridge import bridge
from token_guard.native_tariff import assess
from test_native_bridge import fixture

B=('input','output','read','write')

def build(attempts=None, bounds=None, gateway_rates=None, trace_rates=None):
    # (policy, task, retry index, inclusive prompt, output, read, write, overhead, terminal, outcome)
    attempts=attempts or [('b','t',0,100000,10000,0,0,'0',True,'passed'),('c','t',0,90000,10000,0,80000,'0',True,'passed')]
    bounds=bounds or {'input':('1','1'),'output':('2','2'),'read':('0.2','0.2'),'write':('1.5','2')}
    gr=gateway_rates or dict(zip(B,('1','2','0.2','1')))
    tr=trace_rates or dict(zip(B,('1','2','0.2','0')))
    g,t,n=fixture(len(attempts)); n['prices'][0]['rates']=gr
    tp=copy.deepcopy(n['prices']);tp[0]['rates']=tr
    bindings=[{k:v for k,v in n['prices'][0].items() if k!='rates'}|{'tariff':'shared'}]
    tasks={}; evidence=[]; keys=n['usage_keys']
    for i,(p,task,j,q,o,r,w,over,terminal,outcome) in enumerate(attempts):
        tasks[task]={'input_sha256':'a'*64,'label_revision':'labels-v1','verifier':'verify-v1'}
        ev={'id':'a'+str(i),'policy':p,'task':task,'attempt':j,'runtime_sha256':'a'*64,'label_revision':'labels-v1','verifier':'verify-v1','overhead':dict(verification=over,human='0',tools='0',infrastructure='0'),'terminal':terminal,'outcome':outcome}; evidence.append(ev)
        b=dict(zip(B,(q-r-w,o,r,w))); gc={k:D(b[k])*D(gr[k])/1000000 for k in B}; tc={k:D(b[k])*D(tr[k])/1000000 for k in B}
        g[i].update(prompt_tokens=q,completion_tokens=o,total_tokens=q+o,response_cost=str(sum(gc.values())),status='success' if terminal else 'failure',metadata={'usage_object':{'prompt_tokens':q,'completion_tokens':o,'total_tokens':q+o,'prompt_tokens_details':{'cached_tokens':r,'cache_write_tokens':w}}},cost_breakdown={'input_cost':str(gc['input']+gc['read']+gc['write']),'output_cost':str(gc['output']),'total_cost':str(sum(gc.values())),'tool_usage_cost':'0','cache_read_cost':str(gc['read']),'cache_creation_cost':str(gc['write'])})
        t[i].update(usage_details={keys[k]:b[k] for k in B}|{'total':q+o},cost_details={keys[k]:str(tc[k]) for k in B}|{'total':str(sum(tc.values()))},total_cost=str(sum(tc.values())))
        n['inventory'][i]['zero_cost_verified']=sum(gc.values())==0 or sum(tc.values())==0
    c={'native':n,'trace_estimate_prices':tp,'tariff_bindings':bindings,'tariffs':{'shared':{'reference':'synthetic-rate-contract','rates':{k:{'lower':v[0],'upper':v[1]} for k,v in bounds.items()}}},'tasks':tasks,'baseline':'b','candidate':'c','minimum_savings':'0.01','scope_reference':'synthetic-complete-and-nonoverlapping','attempt_evidence':evidence,'minimum_verified_successes':len(tasks)}
    return g,t,c


def oracle(attempts,bounds):
    outcomes=[]
    for combo in product(*(sorted(set(bounds[k])) for k in B)):
        rates=dict(zip(B,map(F,combo))); total={'b':F(0),'c':F(0)}
        for p,task,j,q,o,r,w,over,term,outcome in attempts:
            total[p]+=F(over)+sum(F(v)*rates[k]/1000000 for k,v in zip(B,(q-r-w,o,r,w)))
        outcomes.append((total['b'],total['c']))
    m=[F('0.99')*b-c for b,c in outcomes]
    return ('conditional_pass' if min(m)>=0 else 'conditional_fail' if max(m)<0 else 'uncertain'),min(m),max(m)

class IntegratedTests(unittest.TestCase):
    def setUp(self): self.g,self.t,self.c=build()
    def run_gate(self): return assess(self.g,self.t,self.c)
    def test_native_divergence_valid(self):
        self.assertEqual(bridge(self.g,self.t,self.c['native'])['status'],'blocked')
        r=self.run_gate(); self.assertEqual(r['status'],'conditional_fail'); self.assertEqual(r['logged_estimates_differ_attempts'],1); self.assertIsNone(r['reconciliation']['provider_total_usd'])
        self.assertEqual(list(map(D,r['decision']['cost_intervals_usd']['c'])),[D('.15'),D('.19')])
    def test_matching_estimates_are_not_actual(self):
        g,t,c=build(trace_rates=dict(zip(B,('1','2','0.2','1'))));r=assess(g,t,c);self.assertEqual(r['logged_estimates_differ_attempts'],0);self.assertIsNone(r['reconciliation']['provider_total_usd']);self.assertEqual(r['status'],'conditional_fail')
    def test_quality(self): self.c['attempt_evidence'][1]['outcome']='failed';self.assertEqual(self.run_gate()['status'],'quality_blocked')
    def test_quality_floor_both_fail(self):
        for e in self.c['attempt_evidence']: e['outcome']='failed'
        self.assertEqual(self.run_gate()['status'],'quality_floor_blocked')
    def test_invalid_floor(self):
        for floor in (0,2,True):
            self.c['minimum_verified_successes']=floor;self.assertRaises(Invalid,self.run_gate)
    def test_missing_attempt(self): self.g.pop();self.assertEqual(self.run_gate()['status'],'reconciliation_blocked')
    def test_missing_sidecar(self): self.c['attempt_evidence'].pop();self.assertRaises(Invalid,self.run_gate)
    def test_wrong_hash(self): self.c['attempt_evidence'][1]['runtime_sha256']='b'*64;self.assertRaises(Invalid,self.run_gate)
    def test_wrong_label(self): self.c['attempt_evidence'][1]['label_revision']='v2';self.assertRaises(Invalid,self.run_gate)
    def test_wrong_verifier(self): self.c['attempt_evidence'][1]['verifier']='v2';self.assertRaises(Invalid,self.run_gate)
    def test_missing_overhead(self): self.c['attempt_evidence'][0]['overhead']['human']=None;self.assertRaises(Invalid,self.run_gate)
    def test_duplicate_physical(self): self.c['native']['inventory'][1]['request']=self.c['native']['inventory'][0]['request'];self.assertRaises(Invalid,self.run_gate)
    def test_tariff_unbound(self): self.c['tariff_bindings'][0]['tariff']='other';self.assertRaises(Invalid,self.run_gate)
    def test_unmapped_price(self): self.c['trace_estimate_prices'].append(dict(self.c['trace_estimate_prices'][0],revision='v2'));self.assertRaises(Invalid,self.run_gate)
    def test_conflicting_usage(self): self.t[1]['usage_details']['input']+=1;self.t[1]['usage_details']['total']+=1;self.assertEqual(self.run_gate()['status'],'reconciliation_blocked')
    def test_forged_trace_charge(self): self.t[1]['total_cost']='0.01';self.assertEqual(self.run_gate()['status'],'reconciliation_blocked')
    def test_forged_gateway_charge(self): self.g[1]['cost_breakdown']['cache_creation_cost']='0.07';self.assertEqual(self.run_gate()['status'],'reconciliation_blocked')
    def test_no_raw_contents(self): self.assertNotIn('not copied',json.dumps(self.run_gate()))
    def test_gap(self): self.c['attempt_evidence'][1]['attempt']=1;self.assertRaises(Invalid,self.run_gate)
    def test_cli(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);(p/'g').write_text(''.join(json.dumps(r)+'\n' for r in self.g));(p/'t').write_text(''.join(json.dumps(r)+'\n' for r in self.t));(p/'c').write_text(json.dumps(self.c))
            cmd=[sys.executable,'-m','token_guard.native_tariff','--gateway',str(p/'g'),'--observations',str(p/'t'),'--contract',str(p/'c')];r=subprocess.run(cmd,capture_output=True,text=True);self.assertEqual(r.returncode,3,r.stderr);self.assertEqual(len(json.loads(r.stdout)['receipts']),3)
    def test_known_tariff(self):
        self.c['tariffs']['shared']['rates']['write']={'lower':'1','upper':'1'};self.assertEqual(self.run_gate()['status'],'conditional_pass')
    def test_bad_reasoning_charge(self): self.g[1]['cost_breakdown']['reasoning_cost']='0.001';self.assertEqual(self.run_gate()['status'],'reconciliation_blocked')

if __name__=='__main__': unittest.main()
