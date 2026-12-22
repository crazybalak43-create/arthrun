"""Acceptance and failure paths for the assessment summary."""
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path
from unittest.mock import patch

from test_native_tariff import build
from token_guard.native_tariff import assess, main
from token_guard.pr_summary import render

EX = Path(__file__).resolve().parents[1] / 'examples' / 'assurance'


class SummaryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.p = Path(tmp.name)
        self.g, self.t, self.c = build()
        self.summary = self.p / 'review.md'

    def call(self, summary=True, split=False):
        for name, rows in [('g', self.g), ('t', self.t)]:
            (self.p/name).write_text(''.join(json.dumps(x)+'\n' for x in rows))
        (self.p/'c').write_text(json.dumps(self.c))
        args = ['--gateway', str(self.p/'g'), '--observations', str(self.p/'t'),
                '--contract', str(self.p/'c')]
        if split:
            args.extend(['--pricing', str(EX/'pricing.json')])
        if summary:
            args.extend(['--summary', str(self.summary)])
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(args)
        self.stdout, self.err = out.getvalue(), err.getvalue()
        return code, json.loads(self.stdout)

    def check(self, label, status, exit_code=3):
        code, obj = self.call(False)
        old = self.stdout
        self.assertEqual((code, obj['status']), (exit_code, status))
        self.assertEqual(self.call(), (code, obj))
        self.assertEqual(self.stdout, old)
        self.assertEqual(self.err, '')
        text = self.summary.read_text(encoding='utf-8')
        self.assertIn(label, text)
        return text

    def prices(self, lo, hi):
        self.c['tariffs']['shared']['rates']['write'] = dict(lower=lo, upper=hi)

    def test_regression(self):
        text = self.check('Cost regression', 'conditional_fail')
        for part in ['0.15 to 0.19', '-0.07 to -0.03', '80,000', '1.5 to 2',
                     'Change -0.09'.lower(), '0.12 to 0.16', 'Input fingerprints']:
            self.assertIn(part, text)

    def test_insufficient(self):
        self.prices('1.12', '1.12')
        self.check('Insufficient savings', 'conditional_fail')

    def test_at_target(self):
        self.prices('1.11','1.11')
        self.check('Savings target met', 'conditional_pass', 0)

    def test_uncertainty(self):
        self.prices('1','1.5')
        self.check('Savings target uncertain', 'uncertain')

    def test_direction_unknown(self):
        self.prices('1.12','1.5')
        self.check('cost direction unresolved', 'conditional_fail')

    def test_lost_success(self):
        self.c['attempt_evidence'][1]['outcome']='failed'
        text=self.check('Quality regression', 'quality_blocked')
        self.assertNotIn('Candidate USD', text)

    def test_gain_is_not_loss(self):
        self.c['attempt_evidence'][0]['outcome']='failed'
        self.check('Quality changed', 'quality_blocked')

    def test_offset_losses(self):
        rows=[(p,t,0,1000,10,0,0,'0',True,'passed' if p==t else 'failed')
              for p in 'bc' for t in 'bc']
        self.g,self.t,self.c=build(rows)
        self.c['minimum_verified_successes']=1
        self.check('Lost successes: 1. Newly passing: 1', 'quality_blocked')

    def test_low_quality_floor(self):
        for a in self.c['attempt_evidence']:
            a['outcome']='failed'
        self.check('Quality floor missed', 'quality_floor_blocked')

    def test_missing_floor(self):
        del self.c['minimum_verified_successes']
        self.check('Invalid or missing evidence', 'invalid_evidence', 2)

    def test_no_baseline(self):
        for r in self.c['tariffs']['shared']['rates'].values():
            r['lower']='0'
        self.check('Baseline may cost zero', 'baseline_lower_zero')

    def test_missing_trace(self):
        self.t.pop()
        self.check('Missing gateway or observation', 'reconciliation_blocked', 2)

    def test_no_unknown_overhead(self):
        del self.c['attempt_evidence'][0]['overhead']['tools']
        self.check('Invalid or missing evidence','invalid_evidence',2)

    def test_unsupported_cache(self):
        self.g[0]['cache_hit']=True
        self.check('Unsupported usage', 'reconciliation_blocked', 2)

    def test_no_overwrite(self):
        self.summary.write_text('prior')
        self.assertEqual(self.call()[0],3)
        self.assertTrue(self.err)
        self.assertEqual(self.summary.read_text(),'prior')

    def test_failed_write_with_pass(self):
        self.prices('1','1')
        self.summary=self.p/'absent'/'file'
        code,obj=self.call()
        self.assertEqual((code,obj['status']),(2,'conditional_pass'))
        self.assertIn('Assessment exit 0',self.err)

    def test_render_exception(self):
        with patch('token_guard.pr_summary.render',side_effect=RuntimeError('sensitive')):
            self.assertEqual(self.call()[0],3)
        self.assertFalse(self.summary.exists())
        self.assertNotIn('sensitive',self.err)

    def test_unknown(self):
        text=render({'status':'unknown<script>'},None)
        self.assertIn('Unassessed',text)
        self.assertNotIn('script',text)

    def test_data_not_echoed(self):
        self.g[0]['messages']='@all <script>'
        self.c['scope_reference']='SensitiveAccount'
        self.c['baseline']='SensitivePolicy'
        self.c['attempt_evidence'][0]['policy']='SensitivePolicy'
        self.c['attempt_evidence'][1]['overhead']['human']='0.012'
        text=self.check('Human overhead change: 0.012','conditional_fail')
        self.assertNotIn('Sensitive',text)
        self.assertNotIn('@all',text)

    def test_reusable_prices(self):
        self.c=json.loads((EX/'contract.json').read_text())
        self.g=[json.loads(r) for r in (EX/'gateway.jsonl').read_text().splitlines()]
        self.t=[json.loads(r) for r in (EX/'observations.jsonl').read_text().splitlines()]
        _,old=self.call(False)
        self.c=json.loads((EX/'run.json').read_text())
        code,new=self.call(True,True)
        self.assertEqual(code,3)
        self.assertIn('pricing',new.pop('receipts'))
        old.pop('receipts')
        self.assertEqual(old,new)
        # A second export has independent identities and a human correction.
        self.g[1]['id']='fresh'
        self.assertEqual(self.call(False,True)[0],2)
        self.c['native']['inventory'][1]['gateway_id']='fresh'
        self.c['attempt_evidence'][1]['overhead']['human']='0.01'
        _,updated=self.call(False,True)
        self.assertEqual(updated['decision']['net_savings_interval_usd'],['-0.08','-0.04'])

    def test_no_policy_override(self):
        self.assertEqual(self.call(True,True)[0],2)

    def test_large_repeat(self):
        self.g,self.t,self.c=build([('b','t',0,100,10,0,0,'0',True,'passed')]+
            [('c','t',j,100,10,0,0,'0',j==99,'passed' if j==99 else 'incomplete') for j in range(100)])
        text=self.check('Reconciled attempts: 101', 'conditional_fail')
        self.assertLess(len(text.encode()),8192)

    def test_capture_summary_and_wrong_seal(self):
        from token_guard.attempt_capture import AttemptCapture, split_row, main as capture
        from capture_fixtures import sample
        g,t,template,journal,binding=sample()
        db=self.p/'capture.db'
        cap=AttemptCapture.create(db,template,binding)
        for record in journal:
            a,b=split_row(record)
            cap.finish(cap.begin(a),b)
        seal=cap.seal()
        for name,rows in [('g',g),('t',t)]:
            (self.p/name).write_text(''.join(json.dumps(r)+'\n' for r in reversed(rows)))
        for pin,code,title in [(seal,3,'Cost regression'),('0'*64,2,'Invalid or missing evidence')]:
            args=['assess','--db',str(db),'--gateway',str(self.p/'g'),
                  '--observations',str(self.p/'t'),'--expected-seal',pin]
            path=self.p/(pin+'.md')
            outputs=[]
            for extra in ([],['--summary',str(path)]):
                out=io.StringIO()
                with redirect_stdout(out):
                    self.assertEqual(capture(args+extra),code)
                outputs.append(out.getvalue())
            self.assertEqual(*outputs)
            self.assertIn(title,path.read_text(encoding='utf-8'))
