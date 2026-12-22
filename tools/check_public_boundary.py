"""Fail closed on unexpected package modules or imports in this selective preview."""
import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ALLOWED = set('''__init__ budget core demo evaluate langfuse ledger litellm_adapter
readiness shadow bounded_cost cross_reconcile global_budget langfuse_assurance
native_bridge native_tariff score_assurance tariff_gate trace_cost_assurance
correlation attempt_capture pr_summary review_demo cli'''.split())


def main():
    files = list((ROOT/'src/token_guard').glob('*.py'))
    assert {p.stem for p in files} == ALLOWED, 'unexpected package inventory'
    for path in files:
        for node in ast.walk(ast.parse(path.read_text(encoding='utf-8'))):
            if isinstance(node, ast.ImportFrom) and node.level:
                assert node.module.split('.')[0] in ALLOWED, 'unapproved local dependency'
    # Preserved public research is governed by tools/check_research.py. New
    # research or binaries must not be placed in the package or examples.
    for folder in ('src','examples'):
        assert not any(p.suffix in ('.zip','.whl','.sqlite','.db') for p in (ROOT/folder).rglob('*')), 'unexpected archive/database'
    print('Public package dependency and asset boundary checked.')


if __name__=='__main__':main()
