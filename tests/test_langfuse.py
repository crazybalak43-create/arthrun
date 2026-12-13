"""Constructed schema/CLI adversarial cases; no live data or provider calls."""
import contextlib
import copy
from decimal import Decimal
import gzip
import io
import json
from pathlib import Path
import tempfile
import unittest

from token_guard.core import Event, Invalid
from token_guard.evaluate import compare
from token_guard.langfuse import load_json, main, make_bundle, read_exports, rows
from token_guard.readiness import readiness

BASE = Path(__file__).resolve().parents[1] / 'examples' / 'langfuse'


def fixture():
    return (rows(BASE / 'observations.jsonl'), rows(BASE / 'scores.jsonl'),
            load_json((BASE / 'mapping.json').read_text()))


class IntegrationTests(unittest.TestCase):
    def test_readiness_blocks_cheaper_lower_quality(self):
        bundle, _ = make_bundle(*fixture())
        result = readiness(bundle['manifest'], [Event.from_dict(e) for e in bundle['events']], {}, bundle['evidence'])
        self.assertIn('quality_outcomes_differ', {r['code'] for r in result['reasons']})
        self.assertIn('task_quality_mismatch', {r['code'] for r in result['reasons']})

    def test_decimal_cost_details_and_optional_unknown_columns(self):
        o, s, c = fixture()
        for r in o:
            r['cost_details'] = {'total': r['total_cost']}
            r['future_column'] = {'do_not_export': 'arbitrary content'}
        b, _ = make_bundle(o, s, c)
        self.assertNotIn('arbitrary content', json.dumps(b))
        self.assertEqual(compare(b['manifest'], [Event.from_dict(e) for e in b['events']], {})['policies']['baseline']['fully_loaded_usd'], '0.100')

    def test_cost_details_conflict(self):
        o, s, c = fixture(); o[0]['cost_details'] = {'total': Decimal('.99')}
        with self.assertRaisesRegex(Invalid, 'disagrees'): make_bundle(o, s, c)

    def test_boolean_money_rejected(self):
        o, s, c = fixture(); o[0]['total_cost'] = True
        with self.assertRaises(Invalid): make_bundle(o, s, c)

    def test_zero_with_explicit_attestation(self):
        o, s, c = fixture(); o[0]['total_cost'] = 0; c['attempts'][0]['zero_provider_cost_verified'] = True
        self.assertEqual(make_bundle(o, s, c)[0]['events'][0]['provider_cost'], '0')

    def test_missing_model_group(self):
        o, s, c = fixture(); o[0].pop('provided_model_name')
        with self.assertRaises(Invalid): make_bundle(o, s, c)

    def test_unfinished_generation(self):
        o, s, c = fixture(); o[0]['end_time'] = None
        with self.assertRaisesRegex(Invalid, 'unfinished'): make_bundle(o, s, c)

    def test_reversed_or_invalid_timestamp(self):
        for value in ('2025-01-01 00:00:00.000000', 'nonsense'):
            o, s, c = fixture(); o[0]['end_time'] = value
            with self.assertRaises(Invalid): make_bundle(o, s, c)

    def test_nested_generation_rejected(self):
        o, s, c = fixture(); child = dict(o[0], id='nested', parent_observation_id=o[0]['id']); o.append(child)
        with self.assertRaisesRegex(Invalid, 'nested generations'): make_bundle(o, s, c)

    def test_missing_or_cyclic_parent(self):
        for parent in ('missing', 'generation-0'):
            o, s, c = fixture(); o[0]['parent_observation_id'] = parent
            with self.assertRaisesRegex(Invalid, 'hierarchy'): make_bundle(o, s, c)

    def test_sibling_models_aggregate_once(self):
        o, s, c = fixture(); o.append(dict(o[0], id='sibling', provided_model_name='another-model', total_cost=Decimal('.001')))
        b, _ = make_bundle(o, s, c)
        self.assertEqual(b['events'][0]['provider_cost'], '0.041')
        self.assertEqual(b['events'][0]['model'], 'langfuse-multi-model')
        self.assertEqual(b['events'][0]['event_id'], 'trace-0')
        self.assertEqual(len(b['events']), 5)

    def test_one_unknown_sibling_makes_attempt_unknown(self):
        o, s, c = fixture(); o.append(dict(o[0], id='sibling', total_cost=None))
        self.assertIsNone(make_bundle(o, s, c)[0]['events'][0]['provider_cost'])

    def test_nonprovider_cost_details_cannot_hide_cost(self):
        o, s, c = fixture(); o.append(dict(o[0], id='span', type='SPAN', total_cost=0, cost_details={'tools': Decimal('.01')}))
        with self.assertRaisesRegex(Invalid, 'cost-bearing'): make_bundle(o, s, c)

    def test_observation_session_dataset_or_numeric_score_rejected(self):
        for key, value in [('observation_id', 'generation-0'), ('session_id', 'session'), ('dataset_run_id', 'run'), ('data_type', 'NUMERIC'), ('value', True)]:
            o, s, c = fixture(); s[0][key] = value
            with self.subTest(key=key), self.assertRaisesRegex(Invalid, 'trace-level'):
                make_bundle(o, s, c)

    def test_unmapped_trace_is_visible(self):
        o, s, c = fixture(); o.append(dict(o[0], id='extra', trace_id='extra-trace'))
        self.assertIn({'code': 'unmapped_traces', 'count': 1}, make_bundle(o, s, c)[1])

    def test_nonfinite_and_duplicate_json(self):
        for value in ('{"a":NaN}', '{"a":Infinity}', '{"a":1,"a":2}'):
            with self.assertRaises(Invalid): load_json(value)


class ManifestTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.manifest = self.root / 'manifest.json'
        self.m = dict(version=1, projectId='invented-project', exportSource='OBSERVATIONS',
                      window={'minTimestamp': '2026-01-01T00:00:00Z', 'maxTimestamp': '2026-01-02T00:00:00Z'},
                      maxTimestamp='2026-01-02T00:00:00Z', createdAt='2026-01-02T00:00:01Z',
                      tables=['observations_v2', 'scores'], files=[], futureField='allowed')
        for table, source in [('observations_v2', 'observations.jsonl'), ('scores', 'scores.jsonl')]:
            data = (BASE / source).read_bytes()
            key = f'prefix/invented-project/{table}/2026-01-02.jsonl'
            p = self.root / key; p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(data)
            self.m['files'].append(dict(key=key, table=table, fileType='JSONL', format='jsonl-raw',
                                        compressed=False, contentType='application/x-ndjson',
                                        sizeBytes=len(data), rowCount=len(data.splitlines())))

    def run_import(self):
        self.manifest.write_text(json.dumps(self.m), encoding='utf-8')
        return read_exports([self.manifest], self.root, 'invented-project')

    def test_actual_manifest_format_and_unknown_fields(self):
        o, s, receipts = self.run_import()
        self.assertEqual((len(o), len(s)), (5, 4)); self.assertEqual(len(receipts[0]['files']), 2)
        self.assertEqual(len(receipts[0]['manifest_sha256']), 64)

    def test_gzip_and_adjacent_window_deduplication(self):
        for f in self.m['files']:
            source = self.root / f['key']; data = gzip.compress(source.read_bytes())
            f.update(key=f['key'] + '.gz', compressed=True, format='jsonl-gzip', sizeBytes=len(data))
            (self.root / f['key']).write_bytes(data)
        o, s, _ = self.run_import()
        _, _, c = fixture()
        b, _ = make_bundle(o + o, s + s, c)
        self.assertEqual(len(b['events']), 5)

    def test_manifest_metadata_corruption(self):
        original = copy.deepcopy(self.m)
        for field, value in [('sizeBytes', 1), ('rowCount', 100), ('rowCount', None), ('format', 'JSONL'), ('fileType', 'CSV'), ('compressed', 'false')]:
            self.m = copy.deepcopy(original); self.m['files'][0][field] = value
            with self.subTest(field=field), self.assertRaises(Invalid): self.run_import()

    def test_wrong_version_or_project(self):
        original = copy.deepcopy(self.m)
        for field, value in [('version', 2), ('version', True), ('projectId', 'another')]:
            self.m = copy.deepcopy(original)
            self.m[field] = value
            with self.assertRaises(Invalid): self.run_import()

    def test_unsafe_keys(self):
        for key in ('../escape.jsonl', '/absolute.jsonl', 'C:/file.jsonl', 'prefix\\file.jsonl', 'prefix/../file.jsonl', 'https://host/data.jsonl'):
            self.m['files'][0]['key'] = key
            with self.subTest(key=key), self.assertRaisesRegex(Invalid, 'unsafe'): self.run_import()

    def test_duplicate_key(self):
        self.m['files'].append(dict(self.m['files'][0]))
        with self.assertRaisesRegex(Invalid, 'duplicate'): self.run_import()

    def test_missing_file(self):
        (self.root / self.m['files'][0]['key']).unlink()
        with self.assertRaises(FileNotFoundError): self.run_import()

    def test_cross_project_file(self):
        f = self.m['files'][0]; p = self.root / f['key']
        data = p.read_bytes().replace(b'invented-project', b'another-project')
        p.write_bytes(data); f['sizeBytes'] = len(data)
        with self.assertRaisesRegex(Invalid, 'project mismatch'): self.run_import()

    def test_scores_table_required_even_if_empty(self):
        self.m['files'].pop(); self.m['tables'] = ['observations_v2']
        with self.assertRaisesRegex(Invalid, 'include'): self.run_import()

    def test_empty_score_file_is_valid(self):
        f = self.m['files'][1]; (self.root / f['key']).write_bytes(b''); f.update(sizeBytes=0, rowCount=0)
        self.assertEqual(self.run_import()[1], [])

    def test_nonobject_jsonl(self):
        p = self.root / 'nonobject.jsonl'; p.write_text('[]\n')
        with self.assertRaisesRegex(Invalid, 'objects'): rows(p)

    def test_manifest_cli_reports_readiness_and_refuses_overwrite(self):
        self.run_import()
        dest = self.root / 'bundle.json'
        args = ['--export-manifest', str(self.manifest), '--export-root', str(self.root),
                '--mapping', str(BASE / 'mapping.json'), '--out', str(dest)]
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(main(args), 0)
        report = json.loads(out.getvalue())
        self.assertEqual(report['readiness']['status'], 'missing_evidence')
        before = dest.read_bytes()
        with contextlib.redirect_stderr(io.StringIO()) as err:
            self.assertEqual(main(args), 2)
        self.assertEqual(dest.read_bytes(), before)
        self.assertNotIn(str(dest), err.getvalue())

    def test_cli_malformed_input_redacts_content(self):
        secret_marker = 'private-test-content'
        mapping = self.root / 'bad.json'; mapping.write_text('{'+secret_marker)
        args = ['--observations', str(BASE/'observations.jsonl'), '--scores', str(BASE/'scores.jsonl'),
                '--mapping', str(mapping), '--out', str(self.root/'absent.json')]
        with contextlib.redirect_stderr(io.StringIO()) as err:
            self.assertEqual(main(args), 2)
        self.assertNotIn(secret_marker, err.getvalue())
        self.assertFalse((self.root/'absent.json').exists())

    def test_corrupt_gzip_returns_controlled_error(self):
        data = bytearray(gzip.compress(b'{"private":"sensitive"}\n'))
        data[10:15] = b'\xff' * 5
        p = self.root / 'bad.jsonl.gz'; p.write_bytes(data)
        args = ['--observations', str(p), '--scores', str(BASE/'scores.jsonl'),
                '--mapping', str(BASE/'mapping.json'), '--out', str(self.root/'absent.json')]
        with contextlib.redirect_stderr(io.StringIO()) as err:
            self.assertEqual(main(args), 2)
        self.assertNotIn('sensitive', err.getvalue())
        self.assertFalse((self.root/'absent.json').exists())


if __name__ == '__main__': unittest.main()
