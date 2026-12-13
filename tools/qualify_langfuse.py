"""Offline conventional SQL parity check on the invented Langfuse fixture.

No speed, setup-time, field-performance or economic advantage is measured.
SQL is an independent arithmetic oracle, not an external quality reviewer.
"""
from decimal import Decimal
import json
from pathlib import Path
import sqlite3

from token_guard.core import Event
from token_guard.evaluate import compare
from token_guard.langfuse import load_json, make_bundle, rows
from token_guard.readiness import readiness


def qualify():
    base = Path(__file__).resolve().parents[1] / 'examples' / 'langfuse'
    observations = rows(base / 'observations.jsonl')
    scores = rows(base / 'scores.jsonl')
    mapping = load_json((base / 'mapping.json').read_text())
    scale = 10**12
    def units(value):
        value = Decimal(value) * scale
        if value != value.to_integral_value():
            raise ValueError('SQL oracle precision exceeded')
        return int(value)
    with sqlite3.connect(':memory:') as db:
        db.executescript('''
          CREATE TABLE observations(id TEXT PRIMARY KEY, trace TEXT, cost INTEGER NOT NULL);
          CREATE TABLE scores(id TEXT PRIMARY KEY, trace TEXT, value INTEGER NOT NULL);
          CREATE TABLE attempts(trace TEXT PRIMARY KEY, policy TEXT, task TEXT,
            attempt INTEGER, terminal INTEGER, score TEXT, overhead INTEGER NOT NULL);
        ''')
        db.executemany('INSERT INTO observations VALUES(?,?,?)',
                       [(r['id'], r['trace_id'], units(r['total_cost'])) for r in observations])
        db.executemany('INSERT INTO scores VALUES(?,?,?)',
                       [(r['id'], r['trace_id'], r['value']) for r in scores])
        db.executemany('INSERT INTO attempts VALUES(?,?,?,?,?,?,?)',
                       [(a['trace_id'], a['policy'], a['task'], a['attempt'], int(a['terminal']),
                         a['score_id'], sum(units(v) for v in a['overhead'].values()))
                        for a in mapping['attempts']])
        # Aggregate provider rows before joining attempts, preventing overhead
        # multiplication when a trace contains multiple generations.
        conventional = db.execute('''
          WITH provider AS (SELECT trace, SUM(cost) AS cost FROM observations GROUP BY trace)
          SELECT a.policy, SUM(p.cost + a.overhead), COUNT(*),
            SUM(CASE WHEN a.terminal = 1 AND s.value = 1 THEN 1 ELSE 0 END)
          FROM attempts a JOIN provider p ON p.trace = a.trace
          LEFT JOIN scores s ON s.id = a.score AND s.trace = a.trace
          GROUP BY a.policy ORDER BY a.policy
        ''').fetchall()
    bundle, notes = make_bundle(observations, scores, mapping)
    events = [Event.from_dict(e) for e in bundle['events']]
    report = compare(bundle['manifest'], events, {})
    sql_result = {}
    for policy, total, attempts, successes in conventional:
        cost = Decimal(total) / scale
        expected = report['policies'][policy]
        assert cost == Decimal(expected['fully_loaded_usd'])
        assert (attempts, successes) == (expected['attempts'], expected['verified_successes'])
        unit = cost / successes if successes else None
        assert unit == (Decimal(expected['cost_per_verified_success_usd'])
                        if expected['cost_per_verified_success_usd'] is not None else None)
        sql_result[policy] = dict(fully_loaded_usd=str(cost), attempts=attempts,
                                  successes=successes, cost_per_success=str(unit))
    check = readiness(bundle['manifest'], events, {}, bundle['evidence'])
    assert {'quality_outcomes_differ', 'task_quality_mismatch'} <= {r['code'] for r in check['reasons']}
    return dict(schema=1, fixture='invented; not a real customer export',
                conventional_sql=sql_result, arithmetic_parity=True,
                readiness_codes=[r['code'] for r in check['reasons']], notes=notes,
                usefulness='Reusable offline import, validation, receipts and readiness reporting. A conventional SQL/Python pipeline can reproduce the arithmetic.',
                unmeasured=['developer setup time', 'customer demand', 'performance advantage',
                            'real-export compatibility', 'independent savings'])


if __name__ == '__main__': print(json.dumps(qualify(), indent=2))
