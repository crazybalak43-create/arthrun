import unittest
from decimal import Decimal, localcontext
from token_guard.core import Invalid
from token_guard.score_assurance import numeric_diff, score_diff, score_map, paired_summary, regression_filter

def n(x): return {'type':'NUMERIC','average':x}
def c(*x): return {'type':'CATEGORICAL','values':list(x)}
def p(b,a): return {'baseline':b,'comparison':a}

class ScoreAssuranceTests(unittest.TestCase):
    def test_missing_not_equal(self): self.assertEqual(numeric_diff(None,0)['status'],'unknown')
    def test_equal(self): self.assertEqual(numeric_diff('0.10','0.1')['status'],'equal')
    def test_precision(self):
        with localcontext() as ctx:
            ctx.prec=5
            self.assertEqual(Decimal(numeric_diff('100000.000000000000000001','100000')['delta']),Decimal('1e-18'))
    def test_nonfinite(self):
        for x in ('NaN','Infinity',True,{}):
            with self.subTest(x=x),self.assertRaises(Invalid): numeric_diff(x,0)
    def test_range(self):
        for x in ('1e13','1e-25'):
            with self.assertRaises(Invalid): numeric_diff(x,0)
    def test_category_order(self): self.assertEqual(score_diff(c('a','b'),c('b','a'))['status'],'equal')
    def test_category_counts(self): self.assertEqual(score_diff(c('a','a'),c('a'))['status'],'changed')
    def test_no_consensus(self): self.assertFalse(score_diff(c('a','b'),c('a','b'))['consensus_comparable'])
    def test_empty_category(self):
        with self.assertRaises(Invalid): score_diff(c(),c('a'))
    def test_type_mismatch(self): self.assertEqual(score_diff(n(1),c('a'))['status'],'unknown')
    def test_missing_key(self): self.assertEqual(score_map({}, {'a':n(1)})['a']['status'],'unknown')
    def test_added_key(self): self.assertEqual(score_map({'a':n(1)}, {})['a']['status'],'unknown')
    def test_unpaired(self):
        r=paired_summary([p(n(1),n(1)),p(n(8),None)])
        self.assertIsNone(r['complete_delta']); self.assertEqual(r['paired_delta'],'0')
    def test_equal_mean_regression(self): self.assertEqual(paired_summary([p(n(2),n(1)),p(n(0),n(1))])['regressions'],1)
    def test_direction(self): self.assertEqual(paired_summary([p(n(0),n(1))],higher_is_better=False)['status'],'regression')
    def test_wide_delta(self): self.assertEqual(paired_summary([p(n('-1e12'),n('1e12'))])['improvements'],1)
    def test_delimiter(self): self.assertTrue(regression_filter(c('a|b'),c('a','b'),'CATEGORICAL','differs'))
    def test_missing_filter(self): self.assertIsNone(regression_filter(None,n(1),'NUMERIC','higher'))
    def test_ordinary_filter(self): self.assertTrue(regression_filter(n(0),n(1),'NUMERIC','higher'))
    def test_unsupported_boolean(self): self.assertEqual(score_diff(n(1),n(0),'BOOLEAN')['status'],'unknown')
