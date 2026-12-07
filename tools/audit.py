"""Conservative local release scan. Findings print paths/categories, never secret values.

This heuristic is supplementary to human review, not proof of absence.
"""
import argparse
import json
import os
from pathlib import Path
import re

PATTERNS = {
    'private-key': re.compile(r'-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----'),
    'provider-key': re.compile(r'\bsk-[A-Za-z0-9_-]{20,}'),
    'github-token': re.compile(r'\b(?:ghp_|github_pat_)[A-Za-z0-9_]{20,}'),
    'aws-key-id': re.compile(r'\bAKIA[0-9A-Z]{16}\b'),
    'unqualified-savings-claim': re.compile(r'(?i)\b(?:guaranteed\s+savings|proven\s+savings|save\s+[0-9]+%|reduces\s+costs\s+by\s+[0-9]+%)\b'),
}
EXCLUDED = {'.git', '.venv', '__pycache__', 'build', 'dist', 'demo-output'}


def scan(root):
    findings = []
    checked = 0
    ambient = [os.environ[k] for k in ('OPENAI_API_KEY', 'ANTHROPIC_API_KEY') if len(os.environ.get(k, '')) >= 16]
    for path in sorted(root.rglob('*')):
        relative = path.relative_to(root)
        if not path.is_file() or any(p in EXCLUDED or p.endswith('.egg-info') for p in relative.parts):
            continue
        if path.suffix in {'.pyc', '.sqlite3', '.whl', '.gz', '.zip'}:
            continue
        checked += 1
        if path.name.startswith('.env') or path.suffix in {'.pem', '.key'}:
            findings.append(dict(path=str(relative), category='credential-file'))
        try:
            content = path.read_text(encoding='utf-8')
        except UnicodeError:
            findings.append(dict(path=str(relative), category='unexpected-binary'))
            continue
        for category, pattern in PATTERNS.items():
            if pattern.search(content):
                findings.append(dict(path=str(relative), category=category))
        if any(value in content for value in ambient):
            findings.append(dict(path=str(relative), category='ambient-credential'))
    return dict(files_checked=checked, findings=findings,
                scope='source/docs/fixtures; generated demos and distribution artifacts excluded',
                caveat='Heuristic scan plus manual review; not a guarantee of absence.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output')
    args = parser.parse_args()
    result = scan(Path(__file__).resolve().parents[1])
    rendered = json.dumps(result, indent=2) + '\n'
    if args.output: Path(args.output).write_text(rendered, encoding='utf-8')
    print(rendered)
    raise SystemExit(bool(result['findings']))


if __name__ == '__main__': main()
