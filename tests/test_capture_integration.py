"""Public capture integration: missing native evidence must prevent assessment."""
import copy
import tempfile
import unittest
from pathlib import Path
from token_guard.attempt_capture import AttemptCapture, CaptureError, captured_assessment, split_row
from token_guard.correlation import compile_contract, CorrelationError
from token_guard.native_tariff import assess
from capture_fixtures import sample, split
from test_native_tariff import build


class CaptureIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.g, self.t, self.template, self.rows, self.binding = sample()
        self.capture = AttemptCapture.create(Path(self.tmp.name)/'capture.db', self.template, self.binding)

    def fill(self):
        for row in self.rows:
            start, finish = split_row(row)
            self.capture.finish(self.capture.begin(start), finish)
        return self.capture.seal()

    def test_decision_parity_without_optimizer(self):
        seal = self.fill()
        contract, _ = compile_contract(self.g, self.t, self.template, self.rows, self.binding)
        result = captured_assessment(self.g, self.t, self.capture, expected_seal=seal)
        self.assertEqual(result['decision'], assess(self.g, self.t, contract)['decision'])
        self.assertTrue(result['capture_receipt']['external_seal_checked'])

    def test_missing_both_streams_blocked(self):
        seal = self.fill()
        with self.assertRaises(CorrelationError):
            captured_assessment(self.g[:-1], self.t[:-1], self.capture, expected_seal=seal)

    def test_wrong_retained_seal(self):
        self.fill()
        with self.assertRaises(CaptureError):
            captured_assessment(self.g, self.t, self.capture, expected_seal='0'*64)

    def test_absent_retained_seal(self):
        self.fill()
        with self.assertRaises(CaptureError):
            captured_assessment(self.g, self.t, self.capture, expected_seal=None)

    def test_duplicate_correlation(self):
        self.g[1]['metadata']['arthrun_attempt'] = self.g[0]['metadata']['arthrun_attempt']
        with self.assertRaises(CorrelationError):
            compile_contract(self.g, self.t, self.template, self.rows, self.binding)

    def test_correlated_source_order_independent(self):
        a, _ = compile_contract(self.g, self.t, self.template, self.rows, self.binding)
        b, _ = compile_contract(self.g[::-1], self.t[::-1], self.template, self.rows[::-1], self.binding)
        self.assertEqual(a, b)

    def test_failed_retry_omission_blocked(self):
        g,t,template,rows,binding = split(*build([
            ('b','t',0,100000,0,0,0,'0',True,'passed'),
            ('c','t',0,100000,0,0,0,'0',False,'incomplete'),
            ('c','t',1,60000,0,0,0,'0',True,'passed')]))
        capture = AttemptCapture.create(Path(self.tmp.name)/'retry.db', template, binding)
        for row in rows:
            start, finish = split_row(row)
            capture.finish(capture.begin(start), finish)
        seal = capture.seal()
        result = captured_assessment(g,t,capture,expected_seal=seal)
        self.assertEqual(result['status'], 'conditional_fail')
        with self.assertRaises(CorrelationError):
            captured_assessment([g[0],g[2]],[t[0],t[2]],capture,expected_seal=seal)

    def test_wrong_model_alias_blocked(self):
        self.g[0]['model'] = 'wrong'
        with self.assertRaises(CorrelationError):
            compile_contract(self.g,self.t,self.template,self.rows,self.binding)

    def test_unsupported_correlation_path(self):
        self.binding['gateway_path'] = ['model']
        with self.assertRaises(CorrelationError):
            compile_contract(self.g,self.t,self.template,self.rows,self.binding)
