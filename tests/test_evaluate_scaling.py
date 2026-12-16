"""Synthetic regression coverage for one-snapshot matched evaluation."""
from dataclasses import replace
from unittest import TestCase
from unittest.mock import patch
from token_guard.core import Event, Price, Usage, Invalid, fingerprint
from token_guard.evaluate import compare


def fixture(n=5):
    m = dict(schema=1, workflow='work', dataset_revision='data', verifier='verify',
             execution_revision='run', synthetic=True,
             tasks={f'task-{i}': fingerprint(i) for i in range(n)},
             policies={p: dict(revision='v1', description=p) for p in ('baseline', 'candidate')})
    sha = fingerprint(m)
    price = Price('model', 'v1', '2', '8', '1')
    usage = Usage(1000, 200, 100)
    events = [Event(f'{p}-{t}', sha, 'work', p, t, 0, 'model', usage,
                    'modeled_replay', 'modeled_replay', 'v1', str(price.cost(usage)),
                    dict(verification='0.001', human='0', tools='0', infrastructure='0'),
                    'passed', 'verify', True, True)
              for p in m['policies'] for t in m['tasks']]
    return m, events, {('model', 'v1'): price}


class SnapshotTests(TestCase):
    def test_one_manifest_hash(self):
        m, events, prices = fixture(50)
        with patch('token_guard.evaluate.fingerprint', wraps=fingerprint) as hash_fn:
            report = compare(m, events, prices)
        self.assertEqual(hash_fn.call_count, 1)
        self.assertEqual(report['manifest_sha256'], fingerprint(m))
        self.assertEqual(report['policies']['baseline']['fully_loaded_usd'], '0.2250')

    def test_iterator_mutation_cannot_change_snapshot(self):
        m, events, prices = fixture()
        expected = compare(m, events, prices)
        def mutate():
            yield events[0]
            m['tasks']['task-0'] = '0'*64
            yield from events[1:]
        self.assertEqual(compare(m, mutate(), prices), expected)
        self.assertNotEqual(fingerprint(m), expected['manifest_sha256'])

    def test_wrong_binding_still_rejected(self):
        m, events, prices = fixture()
        events[-1] = replace(events[-1], manifest_sha256='0'*64)
        with self.assertRaisesRegex(Invalid, 'outside matched manifest'):
            compare(m, events, prices)

    def test_missing_task_still_rejected(self):
        m, events, prices = fixture()
        with self.assertRaisesRegex(Invalid, 'missing task'):
            compare(m, events[:-1], prices)

    def test_unknown_cost_still_rejected(self):
        m, events, prices = fixture()
        events[-1] = replace(events[-1], provider_cost=None)
        with self.assertRaisesRegex(Invalid, 'uncertain accounting'):
            compare(m, events, prices)

    def test_duplicate_still_rejected(self):
        m, events, prices = fixture()
        with self.assertRaisesRegex(Invalid, 'duplicate event'):
            compare(m, events + events[:1], prices)
