import copy
import json
import os
import subprocess
import sys
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path
from token_guard.core import Invalid
from token_guard.native_bridge import bridge, decode, load_jsonl


def fixture(n=1):
    g=[]; t=[]; inv=[]
    for a in range(n):
        i=str(a)
        g.append({'id':'g'+i,'model':'test-model','call_type':'completion','status':'success','cache_hit':False,
                  'prompt_tokens':1000,'completion_tokens':200,'total_tokens':1200,'response_cost':'0.0027',
                  'metadata':{'usage_object':{'prompt_tokens':1000,'completion_tokens':200,'total_tokens':1200,
                                             'prompt_tokens_details':{'cached_tokens':300,'cache_write_tokens':100}}},
                  'cost_breakdown':{'input_cost':'0.0017','output_cost':'0.001','tool_usage_cost':'0','total_cost':'0.0027','cache_read_cost':'0.00015','cache_creation_cost':'0.00035'},
                  'messages':'not copied','response':'not copied'})
        t.append({'id':'l'+i,'trace_id':'trace'+i,'project_id':'p','type':'GENERATION','start_time':'2026-12-15T00:00:00Z','end_time':'2026-12-15T00:00:01Z',
                  'provided_model_name':'test-model','usage_details':{'input':600,'output':200,'input_cached_tokens':300,'cache_creation_input_tokens':100,'total':1200},
                  'total_cost':'0.0027','cost_details':{'input':'0.0012','output':'0.001','input_cached_tokens':'0.00015','cache_creation_input_tokens':'0.00035','total':'0.0027'},'input':'not copied'})
        inv.append({'attempt':'a'+i,'provider':'test-provider','account':'acct','request':'r'+i,'model':'test-model','revision':'v1',
                    'gateway_id':'g'+i,'observation_id':'l'+i,'trace_id':'trace'+i,'gateway_model':'test-model','langfuse_model':'test-model','zero_cost_verified':False})
    c={'project_id':'p','attestation':'caller-reviewed-flat-text-inclusive-provider-cost-complete-inventory','inventory':inv,
       'prices':[{'provider':'test-provider','model':'test-model','revision':'v1','rates':{'input':'2','output':'5','read':'0.5','write':'3.5'}}],
       'usage_keys':{'input':'input','output':'output','read':'input_cached_tokens','write':'cache_creation_input_tokens'}}
    return g,t,c


class TestBridge(unittest.TestCase):
    def setUp(self): self.g,self.t,self.c=fixture()
    def run_bridge(self): return bridge(self.g,self.t,self.c)
    def blocked(self):
        x=self.run_bridge(); self.assertEqual(x['status'],'blocked'); self.assertIsNone(x['provider_total_usd'])
    def test_clean(self):
        r=self.run_bridge(); self.assertEqual(r['status'],'reconciled_supplied_inventory'); self.assertEqual(Decimal(r['provider_total_usd']),Decimal('.0027')); self.assertNotIn('not copied',json.dumps(r))
    def test_many(self):
        self.g,self.t,self.c=fixture(50); self.assertEqual(Decimal(self.run_bridge()['provider_total_usd']),Decimal('.135'))
    def test_missing_gateway(self): self.g.clear(); self.blocked()
    def test_missing_trace(self): self.t.clear(); self.blocked()
    def test_duplicate(self):
        self.t.append(copy.deepcopy(self.t[0])); self.assertRaises(Invalid,self.run_bridge)
    def test_unmapped(self): self.g.append(dict(self.g[0],id='extra')); self.blocked()
    def test_project(self): self.t[0]['project_id']='wrong'; self.blocked()
    def test_trace(self): self.t[0]['trace_id']='wrong'; self.blocked()
    def test_model(self): self.g[0]['model']='other'; self.blocked()
    def test_incomplete(self): self.t[0]['end_time']=None; self.blocked()
    def test_bad_timestamp(self): self.t[0]['end_time']='garbage'; self.blocked()
    def test_cache_hit(self): self.g[0]['cache_hit']=True; self.blocked()
    def test_unknown_cache_hit(self): self.g[0].pop('cache_hit'); self.blocked()
    def test_missing_cache_count(self): self.g[0]['metadata']['usage_object']['prompt_tokens_details'].pop('cache_write_tokens'); self.blocked()
    def test_alias_conflict(self): self.g[0]['metadata']['usage_object']['cache_read_input_tokens']=0; self.blocked()
    def test_gateway_total(self): self.g[0]['total_tokens']=999; self.blocked()
    def test_trace_total(self): self.t[0]['usage_details']['total']=999; self.blocked()
    def test_unsupported_bucket(self): self.t[0]['usage_details']['output_reasoning_tokens']=1; self.blocked()
    def test_bad_trace_split(self):
        self.t[0]['cost_details']['input']='0.0011'; self.t[0]['cost_details']['output']='0.0011'; self.blocked()
    def test_bad_gateway_split(self):
        self.g[0]['cost_breakdown']['input_cost']='0.0016'; self.g[0]['cost_breakdown']['output_cost']='0.0011'; self.blocked()
    def test_tool_charge(self): self.g[0]['cost_breakdown']['tool_usage_cost']='0.001'; self.blocked()
    def test_zero_unverified(self): self.g[0]['response_cost']='0'; self.blocked()
    def test_zero_verified(self):
        self.c['inventory'][0]['zero_cost_verified']=True
        self.c['prices'][0]['rates']={k:'0' for k in self.c['usage_keys']}
        self.g[0]['response_cost']='0'; self.g[0]['cost_breakdown']={k:'0' for k in self.g[0]['cost_breakdown']}
        self.t[0]['total_cost']='0'; self.t[0]['cost_details']={k:'0' for k in self.t[0]['cost_details']}
        self.assertEqual(Decimal(self.run_bridge()['provider_total_usd']),0)
    def test_price_error(self): self.g[0]['zero_cost_diagnostic']={'reason':'missing_pricing_key'}; self.blocked()
    def test_unsupported_usage(self): self.g[0]['metadata']['usage_object']['completion_tokens_details']={'audio_tokens':1}; self.blocked()
    def test_usage_key_collision(self): self.c['usage_keys']['read']='input'; self.assertRaises(Invalid,self.run_bridge)
    def test_duplicate_json(self): self.assertRaises(Invalid,decode,b'{"id":"a","id":"b"}')
    def test_nonfinite_json(self): self.assertRaises(Invalid,decode,b'{"cost":NaN}')
    def test_numeric_json_precision(self): self.assertEqual(decode(b'{"cost":0.0027}')['cost'],Decimal('0.0027'))
    def test_failed_gateway_still_counted(self): self.g[0]['status']='failure'; self.assertEqual(Decimal(self.run_bridge()['provider_total_usd']),Decimal('.0027'))
    def test_cli(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); g=p/'g.jsonl'; t=p/'t.jsonl'; c=p/'c.json'
            g.write_text(json.dumps(self.g[0])+'\n'); t.write_text(json.dumps(self.t[0])+'\n'); c.write_text(json.dumps(self.c))
            cmd=[sys.executable,'-m','token_guard.native_bridge','--gateway',str(g),'--observations',str(t),'--contract',str(c)]
            r=subprocess.run(cmd,capture_output=True,text=True); self.assertEqual(r.returncode,0,r.stderr); self.assertIn('receipts',json.loads(r.stdout))
            g.write_text('{"id":"secret-value","id":"duplicate"}\n'); r=subprocess.run(cmd,capture_output=True,text=True)
            self.assertEqual(r.returncode,2); self.assertNotIn('secret-value',r.stdout+r.stderr)

if __name__=='__main__': unittest.main()
