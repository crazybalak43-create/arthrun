import copy
import json
from pathlib import Path
import unittest
from token_guard.langfuse import make_bundle, load_json, rows
from token_guard.core import Event, Invalid
from token_guard.evaluate import compare

BASE=Path(__file__).resolve().parents[1]/'examples'/'langfuse'

def load():
    return rows(BASE/'observations.jsonl'),rows(BASE/'scores.jsonl'),load_json((BASE/'mapping.json').read_text())

def result(o,s,c):
    b,n=make_bundle(o,s,c)
    return compare(b['manifest'],[Event.from_dict(e) for e in b['events']],{}),n

class BridgeTests(unittest.TestCase):
    def test_end_to_end(self):
        r,n=result(*load())
        self.assertEqual(r['policies']['baseline']['fully_loaded_usd'],'0.100')
        self.assertEqual(r['policies']['candidate']['fully_loaded_usd'],'0.060')
        self.assertEqual(r['policies']['baseline']['cost_per_verified_success_usd'],'0.050')
        self.assertEqual(r['policies']['candidate']['cost_per_verified_success_usd'],'0.060')
        self.assertEqual(n,[])
        self.assertEqual(r['evidence'],[['estimate','estimate']])
    def test_missing_cost(self):
        o,s,c=load(); o[0].pop('total_cost')
        with self.assertRaisesRegex(Invalid,'missing cost'): result(o,s,c)
    def test_zero_not_attested(self):
        o,s,c=load(); o[0]['total_cost']=0
        b,n=make_bundle(o,s,c); self.assertIsNone(b['events'][0]['provider_cost'])
        self.assertIn('zero_cost_unverified',[x['code'] for x in n])
    def test_missing_overhead(self):
        o,s,c=load(); c['attempts'][0]['overhead']['human']=None
        with self.assertRaisesRegex(Invalid,'missing cost'): result(o,s,c)
    def test_missing_terminal_score(self):
        o,s,c=load(); c['attempts'][0]['score_id']=None
        with self.assertRaisesRegex(Invalid,'incomplete task verification'): result(o,s,c)
    def test_wrong_score(self):
        o,s,c=load(); s[0]['trace_id']='not-the-trace'
        with self.assertRaisesRegex(Invalid,'trace-level'): make_bundle(o,s,c)
    def test_cross_policy_label(self):
        o,s,c=load(); a=c['attempts'][2]; a['label_revision']=a['runtime_label_revision']='different'
        with self.assertRaisesRegex(Invalid,'inconsistent label'): make_bundle(o,s,c)
    def test_wrong_runtime(self):
        o,s,c=load(); c['attempts'][0]['runtime_sha256']='0'*64
        with self.assertRaisesRegex(Invalid,'runtime input'): make_bundle(o,s,c)
    def test_retry_gap(self):
        o,s,c=load(); c['attempts'][-1]['attempt']=3
        with self.assertRaisesRegex(Invalid,'attempt sequence'): make_bundle(o,s,c)
    def test_duplicate_identical(self):
        o,s,c=load(); o.append(copy.deepcopy(o[0])); r,_=result(o,s,c)
        self.assertEqual(r['policies']['baseline']['attempts'],2)
    def test_duplicate_conflict(self):
        o,s,c=load(); d=copy.deepcopy(o[0]); d['total_cost']=1; o.append(d)
        with self.assertRaisesRegex(Invalid,'conflicting duplicate'): make_bundle(o,s,c)
    def test_multiple_sibling_generations(self):
        o,s,c=load(); d=copy.deepcopy(o[0]); d['id']='second'; o.append(d)
        b,_=make_bundle(o,s,c)
        self.assertEqual(b['events'][0]['provider_cost'], '0.08')
    def test_cost_bearing_span(self):
        o,s,c=load(); d=copy.deepcopy(o[0]); d.update(id='span',type='SPAN'); o.append(d)
        with self.assertRaisesRegex(Invalid,'additional cost-bearing'): make_bundle(o,s,c)
    def test_unattested_coverage(self):
        o,s,c=load(); c['attempts_complete']=False
        with self.assertRaisesRegex(Invalid,'coverage attestation'): make_bundle(o,s,c)
    def test_json_duplicate_key(self):
        with self.assertRaisesRegex(Invalid,'duplicate JSON'): load_json('{"x":1,"x":2}')

if __name__=='__main__': unittest.main()
