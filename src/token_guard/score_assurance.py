"""Conservative comparison of already supplied score aggregates, not verifier certification."""
from collections import Counter
from decimal import Decimal, InvalidOperation, localcontext
from .core import Invalid


def number(x):
    if isinstance(x, bool) or not isinstance(x, (str, int, float, Decimal)):
        raise Invalid('invalid score')
    try:
        d = Decimal(str(x))
    except InvalidOperation:
        raise Invalid('invalid score') from None
    if not d.is_finite() or abs(d) > Decimal('1e12') or d.as_tuple().exponent < -24:
        raise Invalid('score outside supported finite exact range')
    return d


def numeric_diff(current, baseline):
    if current is None or baseline is None:
        return {'status': 'unknown', 'delta': None}
    with localcontext() as ctx:
        ctx.prec = 64
        d = number(current) - number(baseline)
        return {'status': 'equal' if d == 0 else 'changed', 'delta': str(d)}


def categories(a):
    if not isinstance(a, dict) or a.get('type') != 'CATEGORICAL':
        raise Invalid('categorical aggregate required')
    values = a.get('values')
    if not isinstance(values, list) or not values or any(not isinstance(v, str) for v in values):
        raise Invalid('nonempty string labels required')
    return Counter(values)


def score_diff(current, baseline, data_type=None):
    if current is None or baseline is None:
        return {'status': 'unknown', 'reason': 'missing_score'}
    if not isinstance(current, dict) or not isinstance(baseline, dict):
        raise Invalid('score aggregate required')
    if current.get('type') != baseline.get('type'):
        return {'status': 'unknown', 'reason': 'type_mismatch'}
    kind = current.get('type')
    if kind == 'NUMERIC' and data_type in (None, 'NUMERIC'):
        return numeric_diff(current.get('average'), baseline.get('average'))
    if kind == 'CATEGORICAL' and data_type in (None, 'CATEGORICAL'):
        a, b = categories(current), categories(baseline)
        return {'status': 'equal' if a == b else 'changed',
                'consensus_comparable': len(a) == len(b) == 1,
                'current_counts': dict(sorted(a.items())), 'baseline_counts': dict(sorted(b.items()))}
    return {'status': 'unknown', 'reason': 'unsupported_score_type'}


def score_map(current, baseline):
    if not isinstance(current, dict) or not isinstance(baseline, dict):
        raise Invalid('score maps required')
    return {k: score_diff(current.get(k), baseline.get(k)) for k in sorted(current.keys() | baseline.keys())}


def paired_summary(pairs, *, higher_is_better=True):
    if type(higher_is_better) is not bool or not isinstance(pairs, list) or not pairs:
        raise Invalid('nonempty pairs and explicit direction required')
    with localcontext() as ctx:
        ctx.prec = 64
        unknown = regressions = improvements = equal = 0
        total = Decimal(0)
        for p in pairs:
            r = score_diff(p.get('comparison'), p.get('baseline'), 'NUMERIC')
            if r['status'] == 'unknown':
                unknown += 1
                continue
            d = Decimal(r['delta'])
            total += d
            adjusted = d if higher_is_better else -d
            regressions += adjusted < 0
            improvements += adjusted > 0
            equal += adjusted == 0
        n = len(pairs) - unknown
        return {'status': 'unknown' if unknown else ('regression' if regressions else 'no_regression'),
                'paired_delta': str(total/n) if n else None,
                'complete_delta': str(total/n) if n and not unknown else None,
                'paired_count': n, 'unknown': unknown, 'regressions': regressions,
                'improvements': improvements, 'equal': equal}


def regression_filter(current, baseline, data_type, operator):
    if operator not in ('lower', 'higher', 'differs'):
        raise Invalid('unsupported operator')
    r = score_diff(current, baseline, data_type)
    if r['status'] == 'unknown':
        return None
    if operator == 'differs':
        return r['status'] == 'changed'
    if data_type == 'CATEGORICAL':
        return None
    d = Decimal(r['delta'])
    # Langfuse filter reads baseline relative to comparison.
    return d > 0 if operator == 'lower' else d < 0
