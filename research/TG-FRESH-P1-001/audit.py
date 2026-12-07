"""Offline independent audit. Standard library only; no provider/network calls.

Recomputes costs from raw provider usage rather than trusting summary.json or
predictions' cost fields. Checks response/ledger/task pairing and terminal answers.
"""
import csv
import hashlib
import importlib.util
import json
from collections import defaultdict
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8'))


def jsonl(path):
    return [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines()]


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def terminal_answer(task, checkpoint):
    # Independent of frozen controller.py and verify.py's implementation/state.
    observed = task['initial_observations'] + [
        p for r in task['rounds'][:checkpoint+1] for p in r['updates']]
    query = task['rounds'][checkpoint]['query']
    revision = -1
    selected = None
    product = None
    for event in observed:
        if event['product_id'] == query['product_id'] and event['revision'] > revision:
            revision = event['revision']
            product = event
    require(product is not None, 'No eligible product observation')
    for candidate in product['variants']:
        if candidate['available'] and candidate['color'] == query['color']:
            if selected is None or (candidate['price_cents'], candidate['id']) < (
                    selected['price_cents'], selected['id']):
                selected = candidate
    return dict(product_id=query['product_id'], revision=revision,
                variant_id=None if selected is None else selected['id'],
                price_cents=None if selected is None else selected['price_cents'])


def audit():
    frozen = ROOT/'frozen'
    manifest = read_json(frozen/'freeze.json')
    for name, want in manifest['sha256'].items():
        require(digest(frozen/name) == want, 'Frozen hash mismatch: '+name)
    tasks = read_json(frozen/'tasks.json')
    cfg = read_json(frozen/'config.json')
    prices = read_json(ROOT/'records/prices.json')
    rates = [Decimal(prices['rates'][name]) for name in ['Input', 'Cached input', 'Output']]
    require(rates == [Decimal('0.4'), Decimal('0.1'), Decimal('1.6')], 'Unexpected rates')
    require(prices['unit_tokens'] == 1000000, 'Unexpected price unit')
    for key, rate in zip(['input_usd_per_million', 'cached_input_usd_per_million',
                          'output_usd_per_million'], rates):
        require(Decimal(cfg[key]) == rate, 'Price/config mismatch')
    receipt = read_json(ROOT/'records/redaction_receipt.json')
    require(digest(ROOT/'records/provider_responses.jsonl') == receipt['public_record_sha256'],
            'Sanitized provider record hash mismatch')
    events = jsonl(ROOT/'records/provider_responses.jsonl')
    dispatch = {}; response = {}
    order = {}
    for index, event in enumerate(events):
        require(event['event'] in ['dispatch', 'response'], 'Unknown event')
        group = dispatch if event['event'] == 'dispatch' else response
        slot = event['slot']
        require(slot not in group, 'Duplicate event slot')
        group[slot] = event
        order[(slot, event['event'])] = index
    require(set(dispatch) == set(response), 'Unreconciled dispatch/response')
    require(len(dispatch) == 26, 'Unexpected call count')
    ledger = jsonl(ROOT/'records/budget.jsonl')
    reservations = {int(e['call_id']): e for e in ledger if e['event'] == 'reserved'}
    usage_entries = {int(e['call_id']): e for e in ledger if e['event'] == 'usage'}
    require(len(reservations) == 48, 'Missing planned reservation')
    require(set(usage_entries) == set(response), 'Ledger/response mismatch')
    require(not any(e['event'] in ['halted', 'blocked'] for e in ledger), 'Guard violation')
    per_call_bound = (4096*rates[0] + 256*rates[2])/1000000
    require(all(Decimal(e['bound_usd']) == per_call_bound for e in reservations.values()),
            'Invalid reservation bound')
    reserved = sum((Decimal(e['bound_usd']) for e in reservations.values()), Decimal(0))
    require(reserved == Decimal('0.098304') <= Decimal('0.10'), 'Budget cap failed')
    traces = defaultdict(list)
    totals = {a: dict(input_tokens=0, output_tokens=0, cached_tokens=0,
                     calls=0, cost=Decimal(0)) for a in 'ABC'}
    for slot in sorted(dispatch):
        d, r = dispatch[slot], response[slot]['response']
        require(order[(slot, 'dispatch')] < order[(slot, 'response')], 'Event ordering')
        require(slot in reservations, 'Call not reserved')
        require(r['model'] == cfg['model'] == d['request']['model'], 'Model mismatch')
        require(r['service_tier'] == 'default', 'Unpriced tier')
        require(d['request']['max_completion_tokens'] == 256, 'Output cap mismatch')
        require(not any(key in r for key in ['id', 'system_fingerprint', 'created']),
                'Provider metadata not redacted')
        u = r['usage']; i = u['prompt_tokens']; o = u['completion_tokens']
        c = u['prompt_tokens_details']['cached_tokens']
        require(all(type(n) is int and n >= 0 for n in [i, o, c]), 'Malformed usage')
        require(c <= i <= 4096 and o <= 256 and u['total_tokens'] == i+o, 'Invalid token totals')
        le = usage_entries[slot]
        require([le['input_tokens'], le['output_tokens'], le['cached_tokens']] == [i, o, c],
                'Provider/guard usage mismatch')
        cost = ((i-c)*rates[0] + c*rates[1] + o*rates[2])/1000000
        require(cost <= Decimal(reservations[slot]['bound_usd']), 'Cost exceeds reservation')
        trace_key = (d['task'], d['round'], d['arm'])
        traces[trace_key].append((d, r, cost))
        t = totals[d['arm']]
        t['input_tokens'] += i; t['output_tokens'] += o; t['cached_tokens'] += c
        t['calls'] += 1; t['cost'] += cost
    predictions = jsonl(ROOT/'records/predictions.jsonl')
    by_prediction = {(p['task'], p['round'], p['arm']): p for p in predictions}
    require(len(by_prediction) == len(predictions) == 24, 'Missing or duplicate prediction')
    checkpoints = []; task_rows = []; failures = []
    for task in tasks:
        for round_index in range(2):
            want = terminal_answer(task, round_index)
            # Compare the actual complete B/C API request sequences, not summary totals.
            b = traces[(task['id'], round_index, 'B')]
            c = traces[(task['id'], round_index, 'C')]
            require([x[0]['request'] for x in b] == [x[0]['request'] for x in c],
                    'B/C request difference')
            require([x[1]['usage'] for x in b] == [x[1]['usage'] for x in c],
                    'B/C usage difference')
            for arm in 'ABC':
                key = (task['id'], round_index, arm)
                p = by_prediction[key]; trace = traces[key]
                require(1 <= len(trace) <= 2, 'Unbounded inference turns')
                actual = json.loads(trace[-1][1]['choices'][0]['message']['content'])
                require(actual == p['answer'], 'Prediction differs from actual final response')
                require(len(p['usage']) == len(trace), 'Prediction usage count mismatch')
                for recorded, (_, raw, cost) in zip(p['usage'], trace):
                    u = raw['usage']
                    require([recorded['input_tokens'], recorded['output_tokens'], recorded['cached_tokens']] ==
                            [u['prompt_tokens'], u['completion_tokens'], u['prompt_tokens_details']['cached_tokens']],
                            'Prediction/provider token mismatch')
                    require(Decimal(recorded['api_usd']) == cost, 'Prediction/provider cost mismatch')
                requested = sum('retrieve' in json.loads(raw['choices'][0]['message']['content'])
                                for _, raw, _ in trace[:-1])
                require(p['extra_inference_turns'] == len(trace)-1 == requested ==
                        p['model_retrieval_requests'], 'Turn/retrieval mismatch')
                require(p['retrieval_requests'] == p['prefetch_requests']+requested, 'Retrieval sum mismatch')
                correct = actual == want
                if not correct: failures.append(dict(task=task['id'], checkpoint=round_index, arm=arm))
                checkpoints.append(dict(task=task['id'], checkpoint=round_index, arm=arm,
                                        correct=correct, expected=want, actual=actual))
        for arm in 'ABC':
            selected = [by_prediction[(task['id'], n, arm)] for n in range(2)]
            task_cost = sum((cost for n in range(2) for _, _, cost in
                             traces[(task['id'], n, arm)]), Decimal(0))
            task_rows.append(dict(task=task['id'], scenario=task['kind'], arm=arm,
                correct_checkpoints=sum(x['correct'] for x in checkpoints if x['task']==task['id'] and x['arm']==arm),
                api_usd=str(task_cost), calls=sum(len(traces[(task['id'], n, arm)]) for n in range(2)),
                retrieval_requests=sum(p['retrieval_requests'] for p in selected)))
    # Execute only frozen controller state transitions, never the provider runner.
    spec = importlib.util.spec_from_file_location('frozen_controller', frozen/'controller.py')
    controller = importlib.util.module_from_spec(spec); spec.loader.exec_module(controller)
    for task in tasks:
        b, c = controller.State('B'), controller.State('C')
        for observation in task['initial_observations']:
            b.observe(observation); c.observe(observation)
        for r in task['rounds']:
            for observation in r['updates']: b.observe(observation); c.observe(observation)
            require(b.context() == c.context(), 'Controller state difference')
            require(b.prepare(r['query']) == c.prepare(r['query']), 'Controller preparation difference')
    raw, conventional, tg = [totals[a]['cost'] for a in 'ABC']
    savings = (raw-conventional)/raw*100
    total = raw+conventional+tg
    require(total == Decimal('0.0042504'), 'Reported total not reproduced')
    require(savings.quantize(Decimal('0.01')) == Decimal('24.69'), 'Savings rounding not reproduced')
    require(tg == conventional, 'Unexpected incremental API advantage')
    for arm, t in totals.items():
        selected = [p for p in predictions if p['arm'] == arm]
        t['cost_usd'] = str(t.pop('cost'))
        for metric in ['retrieval_requests','prefetch_requests','model_retrieval_requests',
                       'extra_inference_turns','controller_cpu_ns','controller_wall_ns']:
            t[metric] = sum(p[metric] for p in selected)
    result = dict(audit='PASS', paid_api_calls_by_audit=0, network_calls_by_audit=0,
        evidence=dict(usage='MEASURED_LIVE', expenditure='RECONSTRUCTED_FROM_USAGE_AND_OFFICIAL_PRICES',
                      invoice_verified=False), frozen_hashes_unchanged=True,
        api_usd=str(total), reservation_usd=str(reserved), raw_to_minimized_api_savings_percent=str(savings),
        TG_incremental_api_savings_percent='0', arm_totals=totals,
        checkpoint_correct=sum(x['correct'] for x in checkpoints), checkpoint_count=len(checkpoints),
        quality_failures=failures, statistical_quality_equivalence_established=False,
        classification='INSUFFICIENTLY_INFORMATIVE_TEST_FOR_TG_SPECIFIC_ADVANTAGE',
        explanation='B/C policies and full request traces equivalent; no distinct TG mechanism exercised.',
        protected_looks_added=0, protected_look_counter=8, gates_1_and_2='CLOSED')
    return result, task_rows, checkpoints


def main():
    result, task_rows, checkpoints = audit()
    output = ROOT/'results'; output.mkdir(exist_ok=True)
    (output/'audit.json').write_text(json.dumps(result, indent=2)+'\n', encoding='utf-8')
    (output/'checkpoint_results.json').write_text(json.dumps(checkpoints, indent=2)+'\n', encoding='utf-8')
    with (output/'paired_task_results.csv').open('w', newline='', encoding='utf-8') as handle:
        writer = csv.DictWriter(handle, fieldnames=list(task_rows[0]))
        writer.writeheader(); writer.writerows(task_rows)
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
