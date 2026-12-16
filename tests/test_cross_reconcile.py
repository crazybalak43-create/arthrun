import unittest, copy
from decimal import Decimal
from token_guard.cross_reconcile import cache_counts,reconcile,reconcile_and_gate
from token_guard.core import Invalid, Event, fingerprint

RATES={('provider','model','v1'):{'input':'2','output':'8','read':'0.5','write':'3'}}
def fixture(i=0):
    inv=[]; g=[]; t=[]
    for j in range(2):
        item=dict(attempt=f'a{j}',provider='provider',account='acct',request=f'r{j}',model='model',revision='v1')
        inp=1000+i+j*10; read=200+j*10; write=100; out=50
        buckets=dict(input=inp-read-write,output=out,read=read,write=write)
        cost=str(sum(Decimal(v)*Decimal(RATES['provider','model','v1'][k]) for k,v in buckets.items())/1000000)
        inv.append(item)
        g.append(dict(item,row_id=f'g{j}',basis='provider_flat_text_usd',usage=dict(prompt_tokens=inp,completion_tokens=out,prompt_tokens_details=dict(cached_tokens=read,cache_write_tokens=write)),cost=cost))
        t.append(dict(item,row_id=f't{j}',basis='provider_flat_text_usd',buckets=buckets,cost=cost))
    return inv,g,t,copy.deepcopy(RATES)

class CrossTests(unittest.TestCase):
    def test_clean(self):
        inv,g,t,p=fixture(); r=reconcile(inv,g,t,p)
        self.assertEqual(r['status'],'reconciled_supplied_inventory'); self.assertEqual(Decimal(r['provider_total_usd']),sum(Decimal(x['cost']) for x in g))
    def check_block(self,mutate):
        f=fixture(); mutate(*f); r=reconcile(*f); self.assertEqual(r['status'],'blocked'); self.assertIsNone(r['provider_total_usd'])
    def test_missing_retry_both(self): self.check_block(lambda i,g,t,p:(g.pop(),t.pop()))
    def test_missing_gateway(self): self.check_block(lambda i,g,t,p:g.pop())
    def test_duplicate_distinct_observations(self): self.check_block(lambda i,g,t,p:t.append(dict(t[0],row_id='different')))
    def test_duplicate_gateway(self): self.check_block(lambda i,g,t,p:g.append(copy.deepcopy(g[0])))
    def test_alias_conflict(self): self.check_block(lambda i,g,t,p:g[0]['usage'].update(cache_read_input_tokens=0))
    def test_cache_unknown(self): self.check_block(lambda i,g,t,p:g[0]['usage']['prompt_tokens_details'].pop('cache_write_tokens'))
    def test_false_agreement(self): self.check_block(lambda i,g,t,p:(g[0].update(cost='0'),t[0].update(cost='0')))
    def test_bucket_mismatch(self): self.check_block(lambda i,g,t,p:t[0]['buckets'].update(read=0))
    def test_scope_mismatch(self): self.check_block(lambda i,g,t,p:t[0].update(account='other'))
    def test_price_missing(self): self.check_block(lambda i,g,t,p:p.clear())
    def test_basis_mismatch(self): self.check_block(lambda i,g,t,p:g[0].update(basis='retail_markup'))
    def test_unknown_cost(self): self.check_block(lambda i,g,t,p:t[0].update(cost=None))
    def test_negative_or_fractional(self):
        for n in [-1,0.5,True,None]:
            with self.subTest(n=n): self.check_block(lambda i,g,t,p:g[0]['usage']['prompt_tokens_details'].update(cached_tokens=n))
    def test_explicit_zero(self): self.assertEqual(cache_counts({'cache_read_input_tokens':0,'cache_creation_input_tokens':0}),(0,0))
    def test_equal_alias(self): self.assertEqual(cache_counts({'cache_read_input_tokens':2,'cache_creation_input_tokens':1,'prompt_tokens_details':{'cached_tokens':2,'cache_write_tokens':1,'cache_creation_tokens':1}}),(2,1))
    def test_overlapping_cache(self): self.check_block(lambda i,g,t,p:g[0]['usage']['prompt_tokens_details'].update(cached_tokens=1001))
    def test_duplicate_inventory(self):
        inv,g,t,p=fixture(); inv.append(dict(inv[0],attempt='different'))
        with self.assertRaises(Invalid): reconcile(inv,g,t,p)
    def test_unexpected_attempt(self): self.check_block(lambda i,g,t,p:t.append(dict(t[0],attempt='unexpected',row_id='new')))
    def gate_fixture(self):
        inv,g,t,p=fixture(); m=dict(schema=1,workflow='flow',dataset_revision='v1',verifier='v',execution_revision='v1',tasks={'task':'a'*64},policies={k:dict(revision='v1',description=k) for k in ('base','candidate')},synthetic=True)
        events=[]
        for j,k in enumerate(('base','candidate')):
            events.append(Event(event_id=inv[j]['attempt'],manifest_sha256=fingerprint(m),workflow='flow',policy=k,task='task',attempt=0,model='model',usage=None,usage_evidence='estimate',cost_evidence='estimate',price_revision='v1',provider_cost=g[j]['cost'],overhead={'verification':'0.01' if j==0 else '0.02','human':'0','tools':'0','infrastructure':'0'},verification='passed',verifier='v',terminal=True,synthetic=True))
        return m,events,{}, {},'base','candidate',inv,g,t,p
    def test_gate_fully_loaded(self): self.assertEqual(reconcile_and_gate(*self.gate_fixture())['status'],'conditional_fail')
    def test_gate_quality(self):
        from dataclasses import replace
        f=self.gate_fixture(); f[1][1]=replace(f[1][1],verification='failed'); self.assertEqual(reconcile_and_gate(*f)['status'],'quality_blocked')
    def test_gate_missing_event(self):
        f=self.gate_fixture(); f[1].pop()
        with self.assertRaises(Invalid): reconcile_and_gate(*f)
    def test_gate_blocked_charge(self):
        f=self.gate_fixture(); f[8][0]['cost']='0'; self.assertEqual(reconcile_and_gate(*f)['status'],'reconciliation_blocked')
    def test_gate_no_promotion(self):
        from dataclasses import replace
        f=self.gate_fixture(); f[1][0]=replace(f[1][0],cost_evidence='modeled_replay')
        with self.assertRaises(Invalid): reconcile_and_gate(*f)

if __name__=='__main__': unittest.main()
