"""Fail-closed assurance for the recorded cost of one trace's observation rows.
Not a provider invoice, completeness certificate, or deployment decision.
"""
import argparse
import json
from collections import Counter
from decimal import Decimal
from .core import Invalid, money, identity, decimal_context


@decimal_context
def trace_cost(rows):
    if not isinstance(rows, list) or not rows:
        raise Invalid('nonempty observation list required')
    seen = Counter()
    scopes = set()
    missing = 0
    total = Decimal(0)
    for row in rows:
        if not isinstance(row, dict):
            raise Invalid('observation object required')
        project = identity(row.get('projectId'))
        trace = identity(row.get('traceId'))
        obs = identity(row.get('id'))
        scopes.add((project, trace))
        seen[obs] += 1
        value = row.get('totalCost')
        if value is None:
            missing += 1
        else:
            total += money(value)
    if len(scopes) != 1:
        raise Invalid('one project and trace required')
    duplicates = sum(n-1 for n in seen.values() if n > 1)
    reasons = []
    if duplicates:
        reasons.append('duplicate_observation_identity')
    if missing:
        reasons.append('unknown_observation_cost')
    return {'status': 'blocked' if duplicates else 'unknown' if missing else 'recorded_total',
            'recorded_total_usd': None if reasons else str(total),
            'duplicate_rows': duplicates, 'unknown_cost_rows': missing,
            'rows': len(rows), 'reasons': reasons,
            'scope': 'supplied rows only; no completeness, price, invoice or independence certification'}


def main():
    from .native_bridge import load_json
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('input', help='JSON array of one trace observation rows')
    a=p.parse_args()
    try:
        rows=load_json(a.input)
        result=trace_cost(rows)
    except (Invalid, ValueError, TypeError, OSError, RecursionError):
        p.exit(2, 'Invalid or incomplete evidence\n')
    print(json.dumps(result,indent=2))
    return 0 if result['status']=='recorded_total' else 2


if __name__=='__main__':
    raise SystemExit(main())
