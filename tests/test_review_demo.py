import io
import json
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from token_guard.review_demo import main


class ReviewDemoTests(unittest.TestCase):
    def test_expected_regression_and_exported_inputs(self):
        with TemporaryDirectory() as d:
            target = Path(d) / 'review'
            out = io.StringIO()
            with redirect_stdout(out):
                self.assertEqual(main(['--output', str(target)]), 0)
            result = json.loads((target / 'result.json').read_text())
            self.assertEqual(result['status'], 'conditional_fail')
            self.assertEqual(result['decision']['net_savings_interval_usd'], ['-0.07', '-0.03'])
            self.assertIn('SYNTHETIC EXAMPLE', out.getvalue())
            self.assertIn('Cost regression', (target / 'review.md').read_text())
            self.assertEqual({p.name for p in target.iterdir()},
                             {'gateway.jsonl', 'observations.jsonl', 'contract.json', 'result.json', 'review.md'})

    def test_refuses_existing_directory(self):
        with TemporaryDirectory() as d:
            marker = Path(d) / 'result.json'
            marker.write_text('old result')
            with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as exc:
                main(['--output', d])
            self.assertEqual(exc.exception.code, 2)
            self.assertEqual(marker.read_text(), 'old result')

    def test_unexpected_assessment_is_not_successful_demo(self):
        with TemporaryDirectory() as d, patch('token_guard.review_demo.assess_cli', return_value=0):
            with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as exc:
                main(['--output', str(Path(d) / 'review')])
            self.assertEqual(exc.exception.code, 2)

    def test_inputs_match_public_examples(self):
        from importlib.resources import files
        fixture = json.loads(files('token_guard').joinpath('review_fixture.json').read_text(encoding='utf-8'))
        for name, value in fixture.items():
            path = Path(__file__).resolve().parents[1] / 'examples' / 'assurance' / name
            self.assertEqual(value, path.read_text(encoding='utf-8'))
