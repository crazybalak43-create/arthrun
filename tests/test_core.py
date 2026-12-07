import copy
from dataclasses import replace
from decimal import Decimal
import json
import tempfile
import sqlite3
import unittest
from token_guard.core import Event, Usage, Price, Invalid, money, fingerprint
from token_guard.demo import load_example
from token_guard.evaluate import compare, validate_manifest
from token_guard.ledger import Ledger
from token_guard.budget import BudgetGuard
from token_guard.shadow import opportunity


class Fixture(unittest.TestCase):
    def setUp(self):
        self.data = load_example()
        self.m = self.data['manifest']
        self.events = [Event.from_dict(dict(e, manifest_sha256=fingerprint(self.m))) for e in self.data['events']]
        self.prices = {(p['model'], p['revision']): Price(**p) for p in self.data['prices']}

    def run_compare(self, events=None, manifest=None, prices=None):
        return compare(self.m if manifest is None else manifest, self.events if events is None else events,
                       self.prices if prices is None else prices)


class UsageTests(unittest.TestCase):
    def test_malformed_counts(self):
        for bad in [-1, True, 1.5, '3', None]:
            with self.subTest(bad=bad), self.assertRaises(Invalid):
                Usage(bad, 1, 0)

    def test_invalid_cache(self):
        with self.assertRaises(Invalid):
            Usage(2, 1, 3)

    def test_unknown_cache_cannot_price(self):
        with self.assertRaises(Invalid):
            Price('x', 'v1', '1', '2', '0').cost(Usage(2, 1, None))

    def test_cached_price(self):
        self.assertEqual(Price('x', 'v1', '2', '8', '1').cost(Usage(1000, 200, 100)), Decimal('0.0035'))

    def test_bad_money(self):
        for bad in ['NaN', 'Infinity', '-1', True, 0.1, None, 'oops', '0.0000000000001', '1000000001']:
            with self.subTest(bad=bad), self.assertRaises(Invalid):
                money(bad)


class ComparisonTests(Fixture):
    def test_retries_and_success_denominator(self):
        r = self.run_compare()['policies']
        self.assertEqual(r['baseline']['fully_loaded_usd'], '0.0129')
        self.assertEqual(Decimal(r['candidate']['fully_loaded_usd']), Decimal('0.0102'))
        self.assertEqual(Decimal(r['candidate']['cost_per_verified_success_usd']), Decimal('0.0051'))
        self.assertEqual(r['baseline']['cost_per_verified_success_usd'], '0.0043')
        self.assertEqual(r['candidate']['attempts'], 4)

    def test_missing_prices(self):
        with self.assertRaises(Invalid): self.run_compare(prices={})

    def test_wrong_price(self):
        prices = dict(self.prices)
        prices['example-large', 'fictional-usd-v1'] = Price('example-large', 'fictional-usd-v1', '3', '8', '1')
        with self.assertRaises(Invalid): self.run_compare(prices=prices)

    def test_cost_tampering(self):
        self.events[0] = replace(self.events[0], provider_cost='0')
        with self.assertRaises(Invalid): self.run_compare()

    def test_missing_tasks(self):
        with self.assertRaises(Invalid): self.run_compare(self.events[1:])

    def test_duplicate(self):
        with self.assertRaises(Invalid): self.run_compare(self.events + [self.events[0]])

    def test_gap_in_retries(self):
        self.events[0] = replace(self.events[0], attempt=1)
        with self.assertRaises(Invalid): self.run_compare()

    def test_duplicate_attempt(self):
        self.events.append(replace(self.events[0], event_id='another'))
        with self.assertRaises(Invalid): self.run_compare()

    def test_incomplete_verification(self):
        self.events[0] = replace(self.events[0], verification='incomplete')
        with self.assertRaises(Invalid): self.run_compare()

    def test_nonterminal(self):
        self.events[0] = replace(self.events[0], verification='incomplete', terminal=False)
        with self.assertRaises(Invalid): self.run_compare()

    def test_uncertain_cost(self):
        self.events[0] = replace(self.events[0], provider_cost=None)
        with self.assertRaises(Invalid): self.run_compare()

    def test_unknown_overhead(self):
        self.events[0] = replace(self.events[0], overhead=dict(self.events[0].overhead, human=None))
        with self.assertRaises(Invalid): self.run_compare()

    def test_manifest_binding(self):
        for field in ['execution_revision', 'verifier', 'dataset_revision', 'workflow']:
            m = dict(self.m, **{field: 'different'})
            with self.subTest(field=field), self.assertRaises(Invalid): self.run_compare(manifest=m)

    def test_task_hash_binding(self):
        m = copy.deepcopy(self.m)
        m['tasks']['task-1'] = '0'*64
        with self.assertRaises(Invalid): self.run_compare(manifest=m)

    def test_unknown_policy(self):
        self.events[0] = replace(self.events[0], policy='other')
        with self.assertRaises(Invalid): self.run_compare()

    def test_mixed_evidence(self):
        self.events[0] = replace(self.events[0], cost_evidence='estimate')
        with self.assertRaises(Invalid): self.run_compare()

    def test_zero_success_undefined(self):
        rows = [replace(e, verification='failed') if e.terminal else e for e in self.events]
        self.assertIsNone(self.run_compare(rows)['policies']['baseline']['cost_per_verified_success_usd'])

    def test_manifest_validation(self):
        for mutate in [lambda m: m.update(unknown=True), lambda m: m.update(tasks={}),
                       lambda m: m.update(policies={}), lambda m: m.update(schema=True),
                       lambda m: m['tasks'].update({'task-1': 'bad'})]:
            m = copy.deepcopy(self.m)
            mutate(m)
            with self.assertRaises(Invalid): validate_manifest(m)

    def test_false_measured_label(self):
        with self.assertRaises(Invalid): replace(self.events[0], usage_evidence='measured_usage')

    def test_unknown_event_field(self):
        with self.assertRaises(Invalid): Event.from_dict(dict(self.events[0].to_dict(), extra=1))

    def test_required_overhead(self):
        with self.assertRaises(Invalid): replace(self.events[0], overhead={})


class LedgerTests(Fixture):
    def setUp(self):
        super().setUp()
        self.l = Ledger(':memory:')
        self.addCleanup(self.l.close)

    def test_idempotency_and_conflict(self):
        e = self.events[0]
        self.assertTrue(self.l.append(e))
        self.assertFalse(self.l.append(e))
        with self.assertRaises(Invalid): self.l.append(replace(e, provider_cost='2'))

    def test_roundtrip(self):
        for e in self.events: self.l.append(e)
        self.assertEqual(self.l.events(), self.events)

    def test_persistence(self):
        with tempfile.TemporaryDirectory() as d:
            l = Ledger(d+'/ledger.db')
            l.append(self.events[0])
            l.close()
            l = Ledger(d+'/ledger.db')
            try: self.assertEqual(l.events(), [self.events[0]])
            finally: l.close()

    def test_checksum(self):
        self.l.append(self.events[0])
        self.l.db.execute("UPDATE events SET digest='bad'")
        with self.assertRaises(Invalid): self.l.events()

    def test_external_finalization(self):
        e = replace(self.events[0], terminal=False, verification='incomplete')
        self.l.append(e)
        with self.assertRaises(Invalid): self.l.finalize(e.event_id, 'passed', 'wrong')
        self.l.finalize(e.event_id, 'passed', e.verifier)
        self.assertEqual(self.l.evaluation_events()[0].verification, 'passed')
        self.assertEqual(self.l.events()[0].verification, 'incomplete')
        with self.assertRaises(Invalid): self.l.append(replace(e, event_id='new', attempt=1))

    def test_later_overhead_allocation_preserves_raw_event(self):
        e = replace(self.events[0], overhead={k: None for k in self.events[0].overhead})
        self.l.append(e)
        overhead = dict(verification='0.1', human='0', tools='0', infrastructure='0')
        self.l.allocate_overhead(e.event_id, overhead)
        self.assertEqual(self.l.evaluation_events()[0].overhead, overhead)
        self.assertIsNone(self.l.events()[0].overhead['verification'])
        with self.assertRaises(sqlite3.IntegrityError): self.l.allocate_overhead(e.event_id, overhead)

    def test_unknown_allocation_rejected(self):
        e = replace(self.events[0], overhead={k: None for k in self.events[0].overhead})
        self.l.append(e)
        with self.assertRaises(Invalid): self.l.allocate_overhead(e.event_id, e.overhead)

    def test_finalize_only_last_attempt(self):
        e = replace(self.events[0], terminal=False, verification='incomplete')
        self.l.append(e)
        self.l.append(replace(e, event_id='second', attempt=1))
        with self.assertRaises(Invalid): self.l.finalize(e.event_id, 'passed', e.verifier)

    def test_synthetic_not_invoice(self):
        e = self.events[0]
        self.l.append(e)
        with self.assertRaises(Invalid): self.l.reconcile_invoice(e.event_id, e.provider_cost, 'invoice-1', 'reviewer-1')

    def test_invoice_attestation(self):
        e = replace(self.events[0], synthetic=False, usage_evidence='measured_usage', cost_evidence='reconstructed_expenditure')
        self.l.append(e)
        with self.assertRaises(Invalid): self.l.reconcile_invoice(e.event_id, '9', 'invoice-1', 'reviewer-1')
        self.l.reconcile_invoice(e.event_id, e.provider_cost, 'invoice-1', 'reviewer-1')
        self.assertEqual(self.l.settlements()[e.event_id]['evidence'], 'verified_invoice_settlement')

    def test_shadow_never_claims_savings(self):
        for e in [self.events[0], replace(self.events[0], provider_cost=None)]:
            r = opportunity(e)
            self.assertFalse(r['action_taken'])
            self.assertIsNone(r['counterfactual_savings_usd'])


class BudgetTests(unittest.TestCase):
    def setUp(self):
        self.g = BudgetGuard('0.10')
        self.p = Price('model', 'v1', '10', '20', '5')

    def reserve(self, **overrides):
        args = dict(experiment='exp1', price=self.p, max_input=1000, max_output=1000,
                    max_attempts=2, overhead_upper='0.005', credentials_verified=True, prices_verified=True)
        args.update(overrides)
        return self.g.reserve(**args)

    def test_all_attempts_reserved(self): self.assertEqual(self.reserve(), Decimal('0.07'))
    def test_over_budget(self):
        with self.assertRaises(Invalid): self.reserve(max_attempts=4)
    def test_pending_reservation_counts(self):
        self.reserve()
        with self.assertRaises(Invalid): self.reserve(experiment='exp2')
    def test_unknown_bounds(self):
        for k in ['price', 'max_input', 'max_output', 'max_attempts', 'overhead_upper']:
            with self.subTest(k=k), self.assertRaises(Invalid): self.reserve(**{k: None})
    def test_missing_credentials_or_prices(self):
        for k in ['credentials_verified', 'prices_verified']:
            with self.subTest(k=k), self.assertRaises(Invalid): self.reserve(**{k: False})
    def test_settlement_unknown_blocks(self):
        self.reserve()
        with self.assertRaises(Invalid): self.g.settle('exp1', None)
        self.assertIn('exp1', self.g.pending)
        with self.assertRaises(Invalid): self.reserve(experiment='exp2', max_attempts=1)
    def test_bound_breach_blocks(self):
        self.reserve()
        with self.assertRaises(Invalid): self.g.settle('exp1', '0.08')
        self.assertTrue(self.g.blocked)
    def test_settle_and_reuse(self):
        self.reserve()
        self.g.settle('exp1', '0.04')
        self.assertEqual(self.g.spent, Decimal('0.04'))
        with self.assertRaises(Invalid): self.reserve()
    def test_cached_rate_upper_bound(self):
        self.assertEqual(self.reserve(price=Price('x', 'v1', '1', '20', '10')), Decimal('0.07'))
    def test_invalid_settlement_blocks(self):
        self.reserve()
        with self.assertRaises(Invalid): self.g.settle('exp1', 'NaN')
        self.assertTrue(self.g.blocked)

    def test_oversized_count_rejected(self):
        with self.assertRaises(Invalid): self.reserve(max_input=10**100)

    def test_parallel_reservations_cannot_overcommit(self):
        from concurrent.futures import ThreadPoolExecutor
        def reserve(i):
            try:
                self.reserve(experiment=f'exp-{i}')
                return True
            except Invalid:
                return False
        with ThreadPoolExecutor(max_workers=8) as pool:
            self.assertEqual(sum(pool.map(reserve, range(8))), 1)


if __name__ == '__main__': unittest.main()
