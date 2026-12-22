"""Render an existing assessment. No raw labels, provider text or external I/O."""
from collections import defaultdict
from decimal import Decimal

from .core import decimal_context

NAMES = {'input': 'Ordinary input', 'output': 'Output',
         'read': 'Cache reads', 'write': 'Cache writes'}


def number(value):
    d = Decimal(value)
    if not d.is_finite():
        raise ValueError('non-finite summary value')
    return format(d.normalize(), 'f') if d else '0'


def span(values):
    left, right = map(number, values)
    return left if left == right else f'{left} to {right}'


def quality_counts(contract):
    """Compare terminal outcomes by task, including offsetting losses and gains."""
    passed = {p: set() for p in (contract['baseline'], contract['candidate'])}
    for row in contract['attempt_evidence']:
        if row['terminal'] and row['outcome'] == 'passed':
            passed[row['policy']].add(row['task'])
    base, candidate = passed[contract['baseline']], passed[contract['candidate']]
    return len(base - candidate), len(candidate - base)


def decision_label(result, contract):
    status = result['status']
    if status == 'quality_blocked':
        lost, gained = quality_counts(contract)
        title = 'Quality regression' if lost else 'Quality changed'
        return title, (f'Lost successes: {lost}. Newly passing: {gained}. '
                       'Review changed outcomes before comparing spend.')
    stops = {
        'invalid_evidence': ('Invalid or missing evidence',
                             'Check required files, supported fields, task bindings and overhead.'),
        'reconciliation_blocked': ('Evidence mismatch',
                                   'Check missing or duplicate attempts, usage, prices and unsupported calls.'),
        'quality_floor_blocked': ('Quality floor missed',
                                  'Check verified successes against the required minimum.'),
        'baseline_lower_zero': ('Baseline may cost zero',
                                'Resolve the baseline before claiming percentage savings.'),
    }
    if status in stops:
        return stops[status]
    if status not in ('conditional_pass', 'conditional_fail', 'uncertain'):
        return 'Unassessed', 'Unknown result. Inspect the JSON before relying on this run.'

    # The evaluator already couples common rates. Never subtract independent endpoints.
    lo, hi = map(Decimal, result['decision']['net_savings_interval_usd'])
    if status == 'conditional_pass':
        return 'Savings target met', 'Confirm the supplied rates and evidence scope before rollout.'
    if status == 'uncertain':
        return 'Savings target uncertain', 'Narrow the rate bounds before deciding.'
    if hi < 0:
        return 'Cost regression', 'The candidate costs more across the supplied range. Review the drivers below.'
    if lo >= 0:
        return 'Insufficient savings', 'The change misses the target even at the best supported price.'
    return 'Target missed, cost direction unresolved', 'The candidate may cost more. Review the price bounds.'


def drivers(result, contract):
    """Display matched changes by shared tariff. No per-attempt output or guessed causality."""
    def key(row):
        return row['provider'], row['model'], row['revision']

    binding = {key(r): r['tariff'] for r in contract['tariff_bindings']}
    tariff = {r['attempt']: binding[key(r)] for r in contract['native']['inventory']}
    by_id = {r['id']: r for r in contract['attempt_evidence']}
    usage = defaultdict(lambda: [0, 0])
    estimates = [[Decimal(0), Decimal(0)] for _ in range(2)]
    overhead = defaultdict(lambda: Decimal(0))
    for record in result['reconciliation']['records']:
        ident = record['attempt']
        row = by_id[ident]
        side = int(row['policy'] == contract['candidate'])
        for category, tokens in record['buckets'].items():
            usage[tariff[ident], category][side] += tokens
        for j, source in enumerate(('gateway_estimate_usd', 'trace_estimate_usd')):
            estimates[side][j] += Decimal(record[source])
        for category, value in row['overhead'].items():
            overhead[category] += Decimal(value) * (1 if side else -1)

    lines = []
    if result['logged_estimates_differ_attempts']:
        lines.append('Logged estimates (USD, before overhead). Mismatched attempts: '
                     f"{result['logged_estimates_differ_attempts']}. "
                     f"Gateway {number(estimates[0][0])} → {number(estimates[1][0])}. "
                     f"Trace {number(estimates[0][1])} → {number(estimates[1][1])}.")
    changes = {}
    for (rate_id, category), (before, after) in usage.items():
        if before == after:
            continue
        rates = contract['tariffs'][rate_id]['rates'][category]
        bounds = [Decimal(rates[k]) for k in ('lower', 'upper')]
        delta = sorted((after - before) * rate / 1_000_000 for rate in bounds)
        if category not in changes:
            changes[category] = [0, 0, Decimal(0), Decimal(0), set()]
        item = changes[category]
        item[0] += before
        item[1] += after
        item[2] += delta[0]
        item[3] += delta[1]
        item[4].add(tuple(bounds))
    details = []
    for category, (before, after, low, high, rates) in changes.items():
        rate = (f' at {span(next(iter(rates)))} USD per million'
                if len(rates) == 1 else ' across multiple rates')
        details.append(f'- {NAMES[category]}: {before:,} → {after:,} tokens{rate}. '
                       f'Cost change {span((low, high))} USD.')
    for name in ('verification', 'human', 'tools', 'infrastructure'):
        if overhead[name]:
            details.append(f'- {name.title()} overhead change: {number(overhead[name])} USD.')
    if details:
        lines.extend(['**Changed usage and overhead** (candidate minus baseline, changed rate groups only)',
                      '\n'.join(details)])
    return lines


@decimal_context
def render(result, contract):
    title, action = decision_label(result, contract)
    rows = ['## Arthrun · ' + title, action]
    status = result['status']
    if status in ('conditional_pass', 'conditional_fail', 'uncertain', 'quality_blocked',
                  'quality_floor_blocked', 'baseline_lower_zero'):
        d = result['decision']
        b, c = contract['baseline'], contract['candidate']
        counts = result['verified_successes']
        rows.append(f"Verified successes (baseline → candidate): {counts[b]} → {counts[c]} of {d['tasks']} tasks. "
                    f"Minimum: {result['minimum_verified_successes']}. Reconciled attempts: {d['attempts']}.")
        if status in ('conditional_pass', 'conditional_fail', 'uncertain'):
            costs = d['cost_intervals_usd']
            rows.extend([
                '| Baseline USD | Candidate USD | Savings USD (baseline minus candidate) | Minimum |\n'
                '|---:|---:|---:|---:|\n'
                f"| {span(costs[b])} | {span(costs[c])} | {span(d['net_savings_interval_usd'])} "
                f"| {number(100 * Decimal(contract['minimum_savings']))}% |",
                *drivers(result, contract)])
    if status == 'reconciliation_blocked':
        codes = {r['code'] for r in result['reconciliation']['issues']}
        if 'native attempt coverage missing' in codes:
            rows.append('Missing gateway or observation record for an expected attempt.')
        if any('unsupported' in code for code in codes):
            rows.append('Unsupported usage or pricing detected. Check the supported text-only scope.')
    if 'receipts' in result:
        pins = ' · '.join(f"{name} `{result['receipts'][name]['sha256'][:12]}`"
                          for name in ('gateway', 'observations', 'contract', 'pricing')
                          if name in result['receipts'])
        rows.append('Input fingerprints (SHA-256 prefixes): ' + pins)
    rows.append('_Conditional on supplied evidence. Confirm run freshness, complete retries, '
                'rates and overhead. No invoice or deployment approval._')
    return '\n\n'.join(rows) + '\n'
