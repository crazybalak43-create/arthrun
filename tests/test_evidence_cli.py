import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


class EvidenceCliTests(unittest.TestCase):
    def test_duplicate_keys_rejected_by_all_new_json_commands(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'bad.json'
            path.write_text('{"sentinel":"private-value","sentinel":0}')
            for module,arguments in [('langfuse_assurance',[path,path]),('bounded_cost',[path,path,'--baseline','b','--candidate','c']),
                                     ('trace_cost_assurance',[path]),('cross_reconcile',[path])]:
                with self.subTest(module=module):
                    proc=subprocess.run([sys.executable,'-m','token_guard.'+module,*map(str,arguments)],capture_output=True,text=True)
                    self.assertEqual(proc.returncode,2)
                    self.assertNotIn('private-value',proc.stdout+proc.stderr)

    def test_nonfinite_json_rejected(self):
        from token_guard.native_bridge import decode
        from token_guard.core import Invalid
        for raw in (b'{"value": NaN}',b'{"value": Infinity}',b'{"value": -Infinity}'):
            with self.assertRaises(Invalid):decode(raw)
