"""Offline cross-source, text-only, flat-rate attempt reconciliation.
Requires independently attested attempt IDs, inclusive prompt usage and rate revisions.
No automatic identity inference or authentication; no production dispatch.
"""
from collections import defaultdict
from decimal import Decimal
from .core import Invalid, money, count, identity, exact, decimal_context


def cache_counts(usage):
    """Reject conflicting aliases and distinguish explicit zero from absent data."""
    if not isinstance(usage, dict):
        raise Invalid('usage missing')
    d = usage.get('prompt_tokens_details', {})
    if not isinstance(d, dict):
        raise Invalid('invalid cache details')
    def one(top, aliases):
        values = ([usage[top]] if top in usage else []) + [d[k] for k in aliases if k in d]
        if not values:
            raise Invalid('cache count unknown')
        for v in values:
            count(v)
        if len(set(values)) != 1:
            raise Invalid('conflicting cache aliases')
        return values[0]
    return (one('cache_read_input_tokens', ('cached_tokens',)),
            one('cache_creation_input_tokens', ('cache_write_tokens','cache_creation_tokens')))


@decimal_context
def reconcile(inventory, gateway, traces, prices):
    """Compare two views of each expected physical request, never sum the views.
    Inputs are normalized sidecars, not native export schemas. Rate scope is flat
    USD/M tokens, cache read/write disjoint and included in total input. Amounts
    must be provider charges on the same basis (no markup, taxes or credits).
    Return no complete total if any issue remains. Does not establish completeness
    of the supplied inventory or authenticity of prices/identities/attestations.
    """
    if not isinstance(inventory,list) or not inventory:
        raise Invalid('nonempty attempt inventory required')
    expected = {}
    physical = set()
    for item in inventory:
        exact(item, {'attempt','provider','account','request','model','revision'})
        for v in item.values(): identity(v)
        a = item['attempt']; key = tuple(item[k] for k in ('provider','account','request'))
        if a in expected or key in physical: raise Invalid('duplicate inventory identity')
        expected[a] = item; physical.add(key)
    indexes=[]; issues=[]
    def issue(a, code): issues.append({'attempt':a,'code':code})
    for source, rows in [('gateway',gateway),('trace',traces)]:
        if not isinstance(rows,list): raise Invalid('rows must be list')
        idx=defaultdict(list); obs=set()
        for row in rows:
            if not isinstance(row,dict): raise Invalid('row must be object')
            a=identity(row.get('attempt')); rid=identity(row.get('row_id'))
            if rid in obs: issue(a,source+'_duplicate_row_id')
            obs.add(rid)
            if a not in expected: issue(a,source+'_unexpected_attempt')
            idx[a].append(row)
        indexes.append(idx)
    total=Decimal(0); records=[]
    for a, item in expected.items():
        g,t=(idx[a] for idx in indexes)
        if len(g)!=1 or len(t)!=1:
            issue(a,'attempt_coverage'); continue
        g,t=g[0],t[0]
        try:
            for row in (g,t):
                for k in ('provider','account','request','model','revision'):
                    if row.get(k)!=item[k]: raise Invalid('identity or price revision mismatch')
                if row.get('basis')!='provider_flat_text_usd': raise Invalid('unsupported charge basis')
            p=prices.get((item['provider'],item['model'],item['revision']))
            exact(p, {'input','output','read','write'})
            rates={k:money(v) for k,v in p.items()}
            usage=g.get('usage')
            read,write=cache_counts(usage)
            inp=count(usage.get('prompt_tokens')); out=count(usage.get('completion_tokens'))
            if read+write>inp: raise Invalid('overlapping cache buckets')
            buckets={'input':inp-read-write,'output':out,'read':read,'write':write}
            if not isinstance(t.get('buckets'),dict) or set(t['buckets'])!=set(buckets): raise Invalid('trace buckets unknown')
            for v in t['buckets'].values(): count(v)
            if t['buckets']!=buckets: raise Invalid('cross-source usage mismatch')
            charge=sum((Decimal(buckets[k])*rates[k] for k in buckets),Decimal(0))/Decimal(1000000)
            if money(g.get('cost'))!=charge or money(t.get('cost'))!=charge: raise Invalid('charge mismatch')
            total+=charge
            records.append({'attempt':a,'reconstructed_usd':str(charge),'buckets':buckets})
        except Invalid as e:
            issue(a,str(e))
    return {'status':'blocked' if issues else 'reconciled_supplied_inventory',
            'provider_total_usd':None if issues else str(total),
            'reconciled_attempts':len(records),'expected_attempts':len(expected),
            'records':records,'issues':issues,
            'scope':'caller-attested inventory; flat-rate text only; no invoice or savings certification'}


def reconcile_and_gate(manifest, events, event_prices, bounds, baseline, candidate,
                       inventory, gateway, traces, rates, minimum_savings='0.01'):
    """Bind every reconciled attempt to an existing evaluation event and gate.

    Estimate evidence stays estimate: the old ledger cannot express cache-write
    usage. Mapping requires event_id == attempt ID and event model/revision match.
    External inventory/identity/quality evidence remains caller-attested.
    """
    from .core import Event
    from .bounded_cost import bounded_compare
    report = reconcile(inventory, gateway, traces, rates)
    if report['status'] != 'reconciled_supplied_inventory':
        return {'status':'reconciliation_blocked','reconciliation':report,'decision':None}
    inv={x['attempt']:x for x in inventory}
    charges={x['attempt']:Decimal(x['reconstructed_usd']) for x in report['records']}
    rows=[Event.from_dict(e.to_dict()) for e in events]
    ids=[e.event_id for e in rows]
    if len(set(ids))!=len(ids) or set(ids)!=set(inv):
        raise Invalid('evaluation event coverage mismatch')
    for e in rows:
        item=inv[e.event_id]
        if e.model!=item['model'] or e.price_revision!=item['revision'] or money(e.provider_cost)!=charges[e.event_id]:
            raise Invalid('evaluation charge or price identity mismatch')
        if e.cost_evidence!='estimate':
            raise Invalid('cross-source reconciliation does not promote estimate evidence')
    decision=bounded_compare(manifest,rows,event_prices,bounds,baseline,candidate,minimum_savings)
    return {'status':decision['status'],'reconciliation':report,'decision':decision}


def main():
    import argparse,json
    from pathlib import Path
    from .native_bridge import load_json
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('bundle',help='Normalized JSON inventory, gateway, traces and prices')
    a=p.parse_args()
    try:
        b=load_json(a.bundle)
        rates={}
        for row in b['prices']:
            exact(row,{'provider','model','revision','rates'})
            key=tuple(identity(row[k]) for k in ('provider','model','revision'))
            if key in rates: raise Invalid('duplicate price entry')
            rates[key]=row['rates']
        result=reconcile(b['inventory'],b['gateway'],b['traces'],rates)
    except (Invalid,ValueError,TypeError,KeyError,OSError,RecursionError,ArithmeticError):
        p.exit(2,'Invalid evidence\n')
    print(json.dumps(result,indent=2))
    return 0 if result['status']=='reconciled_supplied_inventory' else 2

if __name__=='__main__':
    raise SystemExit(main())
