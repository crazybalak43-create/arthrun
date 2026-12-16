import unittest
from decimal import Decimal
from token_guard.core import Invalid
from token_guard.trace_cost_assurance import trace_cost


def row(i, cost='0.03', **kw):
    return dict(projectId='p',traceId='t',id=str(i),type='GENERATION',totalCost=cost,**kw)


class TraceCostTests(unittest.TestCase):
    def test_clean(self):
        self.assertEqual(trace_cost([row(1),row(2)])['recorded_total_usd'],'0.06')
    def test_equal_amounts_not_duplicate(self):
        self.assertEqual(trace_cost([row(1),row(2)])['duplicate_rows'],0)
    def test_duplicate(self):
        self.assertEqual(trace_cost([row(1),row(1)])['status'],'blocked')
    def test_conflicting_duplicate(self):
        self.assertIsNone(trace_cost([row(1),row(1,'0.04')])['recorded_total_usd'])
    def test_missing(self):
        self.assertEqual(trace_cost([row(1),row(2,None)])['status'],'unknown')
    def test_missing_field(self):
        r=row(1); del r['totalCost']; self.assertIsNone(trace_cost([r])['recorded_total_usd'])
    def test_all_unknown(self):
        self.assertEqual(trace_cost([row(1,None)])['unknown_cost_rows'],1)
    def test_zero(self):
        self.assertEqual(trace_cost([row(1,'0')])['recorded_total_usd'],'0')
    def test_decimal(self):
        self.assertEqual(trace_cost([row(1,Decimal('0.1')),row(2,Decimal('0.2'))])['recorded_total_usd'],'0.3')
    def test_duplicate_and_missing(self):
        self.assertEqual(len(trace_cost([row(1),row(1,None)])['reasons']),2)
    def test_scope(self):
        r=row(2); r['traceId']='other'; self.assertRaises(Invalid,trace_cost,[row(1),r])
    def test_bad_cost(self):
        for v in [-1,True,'NaN',0.1]:
            with self.subTest(v=v): self.assertRaises(Invalid,trace_cost,[row(1,v)])
    def test_empty(self):
        self.assertRaises(Invalid,trace_cost,[])
    def test_bad_identity(self):
        r=row(1); del r['id']; self.assertRaises(Invalid,trace_cost,[r])
