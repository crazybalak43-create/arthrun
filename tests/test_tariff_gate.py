import copy, unittest, random, itertools, sys
from pathlib import Path
from fractions import Fraction as F
from decimal import Decimal
from tariff_fixtures import contract,row,oracle,true_costs,make_cases,price_bounds
from token_guard.tariff_gate import tariff_compare
from token_guard.core import Invalid

class GateTests(unittest.TestCase):
    def setUp(self): self.c=contract(row('b',100000,10000,0,0),row('c',90000,10000,0,80000),write=('1.5','2'))
    def test_loss(self): self.assertEqual(tariff_compare(self.c)['status'],'conditional_fail')
    def test_loss_dollars(self): self.assertEqual(list(map(F,tariff_compare(self.c)['net_savings_interval_usd'])),[F('-.07'),F('-.03')])
    def test_gain(self):
        c=contract(row('b',100000,10000,0,0),row('c',100000,10000,80000,0),read=('0.1','0.3'))
        self.assertEqual(tariff_compare(c)['status'],'conditional_pass')
    def test_uncertain(self):
        price_bounds(self.c)['write']={'lower':'0.8','upper':'1.5'}
        self.assertEqual(tariff_compare(self.c)['status'],'uncertain')
    def test_shared_cancellation(self):
        c=contract(row('b',100000,10000,0,80000),row('c',90000,10000,0,80000),write=('1','2.5'))
        r=tariff_compare(c); self.assertEqual(r['status'],'conditional_pass'); self.assertEqual(list(map(F,r['net_savings_interval_usd'])),[F('.01')]*2)
    def test_distinct_tariffs_no_cancellation(self):
        c=contract(row('b',100000,10000,0,80000),row('c',90000,10000,0,80000),write=('1','2.5'))
        c['tariffs']['tariff2']=copy.deepcopy(c['tariffs']['tariff1']); c['attempts'][1]['tariff']='tariff2'
        self.assertEqual(tariff_compare(c)['status'],'uncertain')
    def test_quality_regression(self):
        self.c['attempts'][1]['outcome']='failed'; self.assertEqual(tariff_compare(self.c)['status'],'quality_blocked')
    def test_retry_and_overhead(self):
        c=contract(row('b',100000,10000,0,0),row('c',50000,10000,0,0,'0.01'))
        c['attempts'][1].update(terminal=False,outcome='incomplete')
        c['attempts'].append(row('c',50000,10000,0,0,'0.02',idx=1))
        r=tariff_compare(c); self.assertEqual(r['attempts'],3); self.assertEqual(F(r['cost_intervals_usd']['c'][0]),F('.17')); self.assertEqual(r['status'],'conditional_fail')
    def test_missing_attempt(self):
        self.c['attempts'].pop(); self.assertRaises(Invalid,tariff_compare,self.c)
    def test_gap(self):
        self.c['attempts'][1]['attempt']=1; self.assertRaises(Invalid,tariff_compare,self.c)
    def test_duplicate_id(self):
        self.c['attempts'][1]['id']='b0'; self.assertRaises(Invalid,tariff_compare,self.c)
    def test_duplicate_task(self):
        self.c['tasks'].append('task'); self.assertRaises(Invalid,tariff_compare,self.c)
    def test_missing_rate(self):
        del price_bounds(self.c)['write']; self.assertRaises(Invalid,tariff_compare,self.c)
    def test_reversed_rate(self):
        price_bounds(self.c)['write']['lower']='3'; self.assertRaises(Invalid,tariff_compare,self.c)
    def test_unknown_overhead(self):
        self.c['attempts'][0]['overhead_usd']=None; self.assertRaises(Invalid,tariff_compare,self.c)
    def test_overlap(self):
        self.c['attempts'][1]['read']=20000; self.assertRaises(Invalid,tariff_compare,self.c)
    def test_wrong_count(self):
        self.c['attempts'][0]['prompt']=True; self.assertRaises(Invalid,tariff_compare,self.c)
    def test_float_rate(self):
        price_bounds(self.c)['write']['upper']=2.0; self.assertRaises(Invalid,tariff_compare,self.c)
    def test_unknown_tariff(self):
        self.c['attempts'][0]['tariff']='unbound'; self.assertRaises(Invalid,tariff_compare,self.c)
    def test_zero_baseline(self):
        self.c['attempts'][0].update(prompt=0,output=0); self.assertEqual(tariff_compare(self.c)['status'],'baseline_lower_zero')
    def test_threshold_equality(self):
        c=contract(row('b',10000,0,0,0),row('c',9900,0,0,0)); self.assertEqual(tariff_compare(c)['status'],'conditional_pass')
    def test_terminal_incomplete(self):
        self.c['attempts'][0]['outcome']='incomplete'; self.assertRaises(Invalid,tariff_compare,self.c)
    def test_random_oracle(self):
        rng=random.Random(9551)
        for _ in range(500):
            def attempt(p):
                q=rng.randrange(100,100000); r=rng.randrange(q+1); w=rng.randrange(q-r+1); return row(p,q,rng.randrange(1000),r,w,str(Decimal(rng.randrange(50))/10000))
            c=contract(attempt('b'),attempt('c'),read=('0.1','0.9'),write=('1.1','3.1'))
            expected,lo,hi,_=oracle(c); res=tariff_compare(c)
            self.assertEqual(res['status'],expected); self.assertEqual(list(map(F,res['threshold_margin_interval_usd'])),[lo,hi])
    def test_input_immutable(self):
        before=copy.deepcopy(self.c); tariff_compare(self.c); self.assertEqual(before,self.c)
if __name__=='__main__': unittest.main()
