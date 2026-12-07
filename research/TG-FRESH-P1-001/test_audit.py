"""Offline audit integrity tests; never call a model or a provider endpoint."""
import contextlib
import hashlib
import json
from pathlib import Path
import shutil
import socket
import tempfile
import unittest
from unittest.mock import patch
import audit


class AuditTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)/'asset'
        shutil.copytree(Path(__file__).parent, self.root,
                        ignore=shutil.ignore_patterns('__pycache__'))
        self.root_patch = patch.object(audit, 'ROOT', self.root)
        self.root_patch.start(); self.addCleanup(self.root_patch.stop)
        self.socket_patch = patch.object(socket.socket, 'connect', side_effect=AssertionError('Network forbidden'))
        self.socket_patch.start(); self.addCleanup(self.socket_patch.stop)

    def mutate_record(self, fn):
        path = self.root/'records/provider_responses.jsonl'
        events = audit.jsonl(path)
        fn(events)
        path.write_text(''.join(json.dumps(e)+'\n' for e in events), encoding='utf-8')
        # Re-sign redaction digest to test semantic validation beyond file hashing.
        receipt_path = self.root/'records/redaction_receipt.json'
        receipt = audit.read_json(receipt_path)
        receipt['public_record_sha256'] = hashlib.sha256(path.read_bytes()).hexdigest()
        receipt_path.write_text(json.dumps(receipt), encoding='utf-8')

    def test_reconstructs_actual_totals_offline(self):
        result, rows, checkpoints = audit.audit()
        self.assertEqual(result['api_usd'], '0.0042504')
        self.assertEqual(result['TG_incremental_api_savings_percent'], '0')
        self.assertEqual(len(rows), 12)
        self.assertEqual(len(checkpoints), 24)
        self.assertFalse(result['statistical_quality_equivalence_established'])

    def test_rejects_changed_frozen_source(self):
        with (self.root/'frozen/controller.py').open('a') as handle:handle.write('\n# changed\n')
        with self.assertRaisesRegex(ValueError, 'Frozen hash mismatch'):audit.audit()

    def test_rejects_unreconciled_dispatch(self):
        self.mutate_record(lambda events: events.pop())
        with self.assertRaisesRegex(ValueError, 'Unreconciled'):audit.audit()

    def test_rejects_duplicate_response(self):
        self.mutate_record(lambda events: events.append(next(e for e in events if e['event']=='response')))
        with self.assertRaisesRegex(ValueError, 'Duplicate'):audit.audit()

    def test_rejects_invalid_usage(self):
        def change(events):
            e = next(e for e in events if e['event']=='response')
            e['response']['usage']['prompt_tokens'] = -1
        self.mutate_record(change)
        with self.assertRaisesRegex(ValueError, 'Malformed usage'):audit.audit()

    def test_rejects_changed_prices(self):
        path = self.root/'records/prices.json'; data = audit.read_json(path)
        data['rates']['Input'] = '0.8'; path.write_text(json.dumps(data), encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'Unexpected rates'):audit.audit()

    def test_rejects_missing_prediction(self):
        path = self.root/'records/predictions.jsonl'
        path.write_text('\n'.join(path.read_text().splitlines()[:-1])+'\n', encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'Missing or duplicate prediction'):audit.audit()

    def test_rejects_wrong_prediction(self):
        path = self.root/'records/predictions.jsonl'
        rows = audit.jsonl(path); rows[0]['answer']['price_cents'] += 1
        path.write_text(''.join(json.dumps(r)+'\n' for r in rows), encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'Prediction differs'):audit.audit()


if __name__ == '__main__':
    unittest.main()
