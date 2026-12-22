"""Run an installed, offline economic review on clearly invented inputs."""
import argparse
from contextlib import redirect_stdout
from importlib.resources import files
import json
from pathlib import Path

from .native_tariff import main as assess_cli


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', default='arthrun-review-demo',
                        help='New directory for sample inputs and review output')
    args = parser.parse_args(argv)
    target = Path(args.output)
    try:
        target.mkdir(parents=True, exist_ok=False)
    except OSError:
        parser.exit(2, 'Use a new writable output directory. Existing files are not replaced.\n')
    try:
        fixture = json.loads(files('token_guard').joinpath('review_fixture.json').read_text(encoding='utf-8'))
        for name in ('gateway.jsonl', 'observations.jsonl', 'contract.json'):
            (target / name).write_bytes(fixture[name].encode('utf-8'))
        report = target / 'review.md'
        with (target / 'result.json').open('x', encoding='utf-8') as out, redirect_stdout(out):
            code = assess_cli(['--gateway', str(target / 'gateway.jsonl'),
                               '--observations', str(target / 'observations.jsonl'),
                               '--contract', str(target / 'contract.json'),
                               '--summary', str(report)])
        result = json.loads((target / 'result.json').read_text(encoding='utf-8'))
        if code != 3 or result['status'] != 'conditional_fail' or not report.is_file():
            parser.exit(2, 'Demo did not reproduce the expected assessment. Inspect its output files.\n')
        print('SYNTHETIC EXAMPLE: invented usage and prices; no measured savings.')
        print(report.read_text(encoding='utf-8'))
        print('Expected assessment exit: 3 (cost regression). Demo exit: 0 (example completed).')
        print('Inputs, JSON and Markdown saved in:', target)
    except (OSError, ValueError, KeyError):
        parser.exit(2, 'Unable to complete the demo. Inspect the new output directory.\n')
    return 0
