"""One-command native-record economic threshold assurance. Offline, conditional only."""
import argparse
import hashlib
import json
import re
from decimal import Decimal
from .core import Invalid, exact, identity, count, decimal_context, money
from .native_bridge import _bridge, load_jsonl, decode, MAX_BYTES
from .tariff_gate import tariff_compare, amount, BUCKETS


def _price_key(row):
    return tuple(identity(row[k]) for k in ('provider','model','revision'))


def _digest(v):
    if not isinstance(v,str) or not re.fullmatch('[0-9a-f]{64}',v):
        raise Invalid('task digest required')
    return v


@decimal_context
def assess(gateway, observations, contract):
    exact(contract, {'native','trace_estimate_prices','tariff_bindings','tariffs','tasks','baseline','candidate','minimum_savings','scope_reference','attempt_evidence','minimum_verified_successes'})
    native=contract['native']
    exact(native, {'project_id','attestation','inventory','prices','usage_keys'})
    if not isinstance(native['inventory'],list) or not native['inventory']:
        raise Invalid('nonempty inventory required')
    keys={_price_key(i) for i in native['inventory']}
    def prices(rows):
        if not isinstance(rows,list): raise Invalid('price list required')
        out={}
        for r in rows:
            exact(r,{'provider','model','revision','rates'}); k=_price_key(r)
            if k in out: raise Invalid('duplicate price identity')
            exact(r['rates'],set(BUCKETS)); out[k]={b:amount(v) for b,v in r['rates'].items()}
        if set(out)!=keys: raise Invalid('price coverage mismatch')
        return out
    prices(native['prices']); trace_prices=prices(contract['trace_estimate_prices'])
    bindings={}
    if not isinstance(contract['tariff_bindings'],list): raise Invalid('tariff binding list required')
    for r in contract['tariff_bindings']:
        exact(r,{'provider','model','revision','tariff'}); k=_price_key(r)
        if k in bindings: raise Invalid('duplicate tariff binding')
        bindings[k]=identity(r['tariff'])
    if not isinstance(contract['tariffs'],dict) or set(bindings)!=keys or set(bindings.values())!=set(contract['tariffs']):
        raise Invalid('tariff binding coverage mismatch')
    tasks=contract['tasks']
    if not isinstance(tasks,dict) or not tasks: raise Invalid('task evidence required')
    for t,v in tasks.items():
        identity(t); exact(v,{'input_sha256','label_revision','verifier'})
        _digest(v['input_sha256']); identity(v['label_revision']); identity(v['verifier'])
    floor=count(contract['minimum_verified_successes'])
    if not 1<=floor<=len(tasks): raise Invalid('explicit positive quality floor required')
    inv={identity(r['attempt']):r for r in native['inventory']}
    if len(inv)!=len(native['inventory']): raise Invalid('duplicate attempts')
    ev={}
    if not isinstance(contract['attempt_evidence'],list): raise Invalid('attempt evidence list required')
    for row in contract['attempt_evidence']:
        exact(row,{'id','policy','task','attempt','runtime_sha256','label_revision','verifier','overhead','terminal','outcome'})
        a=identity(row['id']); t=identity(row['task']); identity(row['policy']); count(row['attempt'])
        if a in ev or a not in inv or t not in tasks: raise Invalid('attempt evidence scope mismatch')
        if _digest(row['runtime_sha256'])!=tasks[t]['input_sha256'] or row['label_revision']!=tasks[t]['label_revision'] or row['verifier']!=tasks[t]['verifier']:
            raise Invalid('task/label/verifier binding mismatch')
        exact(row['overhead'],{'verification','human','tools','infrastructure'})
        for v in row['overhead'].values(): amount(v)
        ev[a]=row
    if set(ev)!=set(inv): raise Invalid('attempt evidence coverage mismatch')
    rec=_bridge(gateway,observations,native,trace_estimate_prices=trace_prices)
    if rec['status']!='usage_reconciled_estimates_only':
        return {'status':'reconciliation_blocked','reconciliation':rec,'decision':None}
    attempts=[]
    for r in rec['records']:
        a=r['attempt']; e=ev[a]; b=r['buckets']; k=_price_key(inv[a])
        attempts.append({'id':a,'policy':e['policy'],'task':e['task'],'attempt':e['attempt'],
                         'tariff':bindings[k], 'prompt':b['input']+b['read']+b['write'],
                         'output':b['output'],'read':b['read'],'write':b['write'],
                         'overhead_usd':str(sum((amount(v) for v in e['overhead'].values()),Decimal(0))),
                         'terminal':e['terminal'],'outcome':e['outcome']})
    decision=tariff_compare({k:contract[k] for k in ('baseline','candidate','tariffs','minimum_savings','scope_reference')}|{'tasks':list(tasks),'attempts':attempts})
    successes={p:sum(a['policy']==p and a['terminal'] and a['outcome']=='passed' for a in attempts) for p in (contract['baseline'],contract['candidate'])}
    if decision['status']!='quality_blocked' and min(successes.values())<floor:
        decision['status']='quality_floor_blocked'
    return {'status':decision['status'],'reconciliation':rec,'decision':decision,
            'verified_successes':successes,'minimum_verified_successes':floor,
            'logged_estimates_differ_attempts':sum(Decimal(r['gateway_estimate_usd'])!=Decimal(r['trace_estimate_usd']) for r in rec['records']),
            'scope':'conditional on independently justified shared tariffs, complete attempt inventory, disjoint fixed overhead and matched supplied verification; no authenticated invoice, dispatch, or realized savings claim'}


def _read(path):
    with open(path, 'rb') as f:
        raw = f.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise Invalid('contract size limit exceeded')
    return decode(raw), {'sha256': hashlib.sha256(raw).hexdigest(), 'bytes': len(raw)}


def _join(run, pricing):
    """Only reusable pricing and field mappings can come from a separate file."""
    common = {'trace_estimate_prices', 'tariff_bindings', 'tariffs'}
    exact(pricing, common | {'native'})
    exact(pricing['native'], {'prices', 'usage_keys'})
    exact(run, {'native', 'tasks', 'baseline', 'candidate', 'minimum_savings',
                'scope_reference', 'attempt_evidence', 'minimum_verified_successes'})
    exact(run['native'], {'inventory', 'project_id', 'attestation'})
    return run | pricing | {'native': run['native'] | pricing['native']}


def _write_summary(path, result, contract):
    from .pr_summary import render
    report = render(result, contract)
    if len(report.encode('utf-8')) > 8192:
        raise ValueError('summary too large')
    with open(path, 'x', encoding='utf-8', newline='\n') as f:
        f.write(report)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('gateway', 'observations', 'contract'):
        p.add_argument('--' + name, required=True)
    p.add_argument('--pricing', help='Reviewed reusable prices and mappings. Use only with a run-only contract.')
    p.add_argument('--summary', help='Write Markdown to a NEW file. JSON stays on stdout.')
    args = p.parse_args(argv)
    contract = None
    try:
        g, gr = load_jsonl(args.gateway)
        t, tr = load_jsonl(args.observations)
        contract, cr = _read(args.contract)
        receipts = {'gateway': gr, 'observations': tr, 'contract': cr}
        if args.pricing is not None:
            pricing, pr = _read(args.pricing)
            contract = _join(contract, pricing)
            receipts['pricing'] = pr
        result = assess(g, t, contract)
        result['receipts'] = receipts
        print(json.dumps(result, indent=2))
    except (Invalid, ValueError, TypeError, KeyError, OSError, RecursionError):
        result = {'status': 'invalid_evidence', 'decision': None}
        print(json.dumps(result))
    return finish_report(result, contract, args.summary,
                         (args.gateway, args.observations, args.contract, args.pricing))


def finish_report(result, contract, summary_path, inputs):
    import sys
    from pathlib import Path
    code = (0 if result['status'] == 'conditional_pass' else
            2 if result['status'] in ('invalid_evidence', 'reconciliation_blocked') else 3)
    if summary_path is not None:
        try:
            if any(Path(summary_path).resolve() == Path(x).resolve() for x in inputs if x is not None):
                raise ValueError('input path')
            _write_summary(summary_path, result, contract)
        except Exception:
            # A reporting failure must never turn a failure into a pass.
            print('Summary unavailable. Use a new writable path and check JSON. '
                  f'Assessment exit {code}.', file=sys.stderr)
            return code or 2
    return code


if __name__ == '__main__':
    raise SystemExit(main())
