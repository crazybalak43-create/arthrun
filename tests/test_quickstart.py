"""Installable public starter and review must preserve assessment semantics."""
import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from token_guard.quickstart import main as starter, NAMES
from token_guard.review import main as review
from token_guard.native_tariff import assess_files

class QuickstartTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)/'starter'
    def call(self,fn,*args):
        stream=io.StringIO()
        with contextlib.redirect_stdout(stream):
            code=fn(list(args))
        return code,stream.getvalue()
    def test_starter_and_exact_fixture(self):
        code,text=self.call(starter,'--output',str(self.root))
        self.assertEqual(code,0)
        self.assertIn('INVENTED EXAMPLE',text)
        self.assertIn('conditional_fail',text)
        self.assertIn('USD 0.15 to 0.19',text)
        self.assertTrue((self.root/'SYNTHETIC_EXAMPLE.txt').is_file())
        source=Path(__file__).resolve().parents[1]/'examples'/'assurance'
        for name in NAMES:
            self.assertEqual((self.root/name).read_bytes(),(source/name).read_bytes())
    def test_existing_folder_refused_no_overwrite(self):
        self.root.mkdir(); f=self.root/'contract.json'; f.write_text('preserve')
        code,_=self.call(starter,'--output',str(self.root))
        self.assertEqual(code,2); self.assertEqual(f.read_text(),'preserve')
    def test_review_preserves_decision_and_json(self):
        self.call(starter,'--output',str(self.root))
        code,text=self.call(review,'--folder',str(self.root))
        self.assertEqual(code,3); self.assertIn('Do not approve',text)
        code,text=self.call(review,'--folder',str(self.root),'--json')
        self.assertEqual(code,3)
        expected=assess_files(*(self.root/n for n in NAMES)) | {'starter_example': True}
        self.assertEqual(json.loads(text),expected)
        (self.root/'SYNTHETIC_EXAMPLE.txt').unlink()
        code,text=self.call(review,'--folder',str(self.root),'--json')
        self.assertEqual(json.loads(text),expected)
    def test_missing_and_malformed_input(self):
        code,text=self.call(review,'--folder',str(self.root))
        self.assertEqual(code,2); self.assertIn('invalid_evidence',text)
        self.call(starter,'--output',str(self.root))
        (self.root/'contract.json').write_text('{}')
        code,text=self.call(review,'--folder',str(self.root),'--json')
        self.assertEqual(code,2)
        self.assertEqual(json.loads(text)['status'],'invalid_evidence')
    def test_missing_observation_blocks(self):
        self.call(starter,'--output',str(self.root))
        obs=self.root/'observations.jsonl'
        obs.write_text(obs.read_text().splitlines()[0]+'\n')
        code,text=self.call(review,'--folder',str(self.root))
        self.assertEqual(code,2); self.assertIn('reconciliation_blocked',text); self.assertIn('Reconciliation issues:',text)
