"""Conditional matched-cost interval gate; not a savings or deployment certificate."""
from copy import deepcopy
from dataclasses import replace
from decimal import Decimal
from .core import Event, Invalid, exact, money, identity, fingerprint, decimal_context
from .evaluate import compare, validate_manifest


@decimal_context
def bounded_compare(manifest, events, prices, bounds, baseline, candidate, minimum_savings='0.01'):
    """Bounds: {event_id: {unknown overhead field: {lower, upper, reference}}}.

    References are caller attestations, not authenticated evidence. All retries
    included. Independently varying intervals give conservative outer bounds,
    including when real costs are correlated. Never authorize dispatch.
    """
    manifest = deepcopy(manifest)
    bounds = deepcopy(bounds)
    validate_manifest(manifest)
    threshold = money(minimum_savings)
    if threshold > 1 or baseline == candidate or baseline not in manifest['policies'] or candidate not in manifest['policies']:
        raise Invalid('invalid comparison or savings threshold')
    if not isinstance(bounds, dict):
        raise Invalid('bounds must be a mapping')
    low, high, observed, outcomes = [], [], set(), {}
    for original in events:
        e = Event.from_dict(original.to_dict())
        unknown = {k for k,v in e.overhead.items() if v is None}
        supplied = bounds.get(e.event_id, {})
        exact(supplied, unknown)
        if unknown:
            observed.add(e.event_id)
        lo, hi = dict(e.overhead), dict(e.overhead)
        for field, interval in supplied.items():
            exact(interval, {'lower','upper','reference'})
            identity(interval['reference'])
            a, b = money(interval['lower']), money(interval['upper'])
            if a > b:
                raise Invalid('reversed cost bounds')
            lo[field], hi[field] = str(a), str(b)
        low.append(replace(e, overhead=lo))
        high.append(replace(e, overhead=hi))
        if e.terminal:
            outcomes[e.policy,e.task] = e.verification
    if set(bounds) != observed:
        raise Invalid('unused or missing cost bounds')
    # Reuse the complete existing manifest, retry, provenance and cost checks.
    # Endpoint values are hypothetical completions, not measured overhead.
    a, b = compare(manifest, low, prices), compare(manifest, high, prices)
    def total(report, policy):
        return Decimal(report['policies'][policy]['fully_loaded_usd'])
    bl,bh,cl,ch = total(a,baseline),total(b,baseline),total(a,candidate),total(b,candidate)
    equal = all(outcomes[baseline,t] == outcomes[candidate,t] for t in manifest['tasks'])
    successes = a['policies'][baseline]['verified_successes']
    # Exact threshold decision without rounded ratio comparisons.
    if not equal or not successes:
        status = 'quality_blocked'
    elif bl == 0:
        status = 'baseline_lower_zero'
    elif ch <= bl*(1-threshold):
        status = 'conditional_pass'
    elif cl > bh*(1-threshold):
        status = 'conditional_fail'
    else:
        status = 'uncertain'
    return dict(status=status, minimum_savings=str(threshold),
                baseline=baseline,candidate=candidate,manifest_sha256=a['manifest_sha256'],
                bounds_sha256=fingerprint(bounds), synthetic=manifest['synthetic'],
                provider_evidence=a['evidence'], equal_recorded_task_outcomes=equal,
                baseline_cost_interval_usd=[str(bl),str(bh)],candidate_cost_interval_usd=[str(cl),str(ch)],
                net_savings_interval_usd=[str(bl-ch),str(bh-cl)],
                savings_fraction_interval=[str(1-ch/bl) if bl else None,str(1-cl/bh) if bh else None],
                bounded_events=len(observed), action_taken=False,
                limitations='Conditional on supplied bounds and recorded outcomes; no authentication, statistical equivalence, causal savings, or dispatch authorization.')


def main():
    import argparse, json
    from pathlib import Path
    from .core import Price
    from .native_bridge import load_json
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('bundle', help='Existing manifest/events/prices JSON bundle')
    p.add_argument('bounds', help='Separate JSON file of bounds on unknown overhead')
    p.add_argument('--baseline', required=True)
    p.add_argument('--candidate', required=True)
    p.add_argument('--minimum-savings', default='0.01')
    args = p.parse_args()
    try:
        data = load_json(args.bundle)
        bounds = load_json(args.bounds)
        prices = {}
        for raw in data['prices']:
            price = Price(**raw)
            key = (price.model,price.revision)
            if key in prices:
                raise Invalid('duplicate price revision')
            prices[key] = price
        result = bounded_compare(data['manifest'], [Event.from_dict(e) for e in data['events']], prices, bounds, args.baseline, args.candidate, args.minimum_savings)
    except (OSError, ValueError, TypeError, KeyError, RecursionError, ArithmeticError):
        p.exit(2, 'Invalid or incomplete evidence\n')
    print(json.dumps(result, indent=2))
    # A conditional pass is deliberately not a CI/deployment approval signal.
    return 0

if __name__ == '__main__':
    raise SystemExit(main())
