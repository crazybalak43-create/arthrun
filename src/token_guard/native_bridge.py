"""Strict offline bridge: LiteLLM standard logging JSONL + Langfuse observations_v2 JSONL.
Only caller-attested, inclusive, flat-rate text usage; no authentication or dispatch.
"""
import argparse
from decimal import Decimal
from datetime import datetime
import hashlib
import json
from pathlib import Path
from .core import Invalid, count, money, identity, exact, decimal_context
from .cross_reconcile import reconcile, cache_counts

MAX_BYTES = 64 * 1024 * 1024
MAX_LINE = 1024 * 1024
MAX_ROWS = 100_000


def unique_pairs(pairs):
    obj = {}
    for k, v in pairs:
        if k in obj:
            raise Invalid('duplicate JSON key')
        obj[k] = v
    return obj


def decode(raw):
    def invalid_constant(_):
        raise Invalid('nonfinite JSON number')
    return json.loads(raw, parse_float=Decimal, parse_constant=invalid_constant,
                      object_pairs_hook=unique_pairs)


def load_jsonl(path):
    rows, h, size = [], hashlib.sha256(), 0
    with open(path, 'rb') as f:
        while (line := f.readline(MAX_LINE + 1)):
            size += len(line)
            if len(line) > MAX_LINE or size > MAX_BYTES or len(rows) >= MAX_ROWS:
                raise Invalid('input limit exceeded')
            h.update(line)
            if not line.strip():
                raise Invalid('blank JSONL row')
            obj = decode(line)
            if not isinstance(obj, dict):
                raise Invalid('JSONL object required')
            rows.append(obj)
    return rows, {'sha256':h.hexdigest(),'bytes':size,'rows':len(rows)}


def load_json(path):
    """Bounded, exact JSON object/array loading without duplicate-key collapse."""
    with open(path, 'rb') as stream:
        raw = stream.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise Invalid('input limit exceeded')
    return decode(raw)


def index(rows):
    if not isinstance(rows, list):
        raise Invalid('row list required')
    out = {}
    for r in rows:
        if not isinstance(r, dict): raise Invalid('row object required')
        key = identity(r.get('id'))
        if key in out: raise Invalid('duplicate native row ID')
        out[key] = r
    return out


@decimal_context
def bridge(gateway, observations, contract):
    """Strict original mode: require both views to reconcile to one exact price table."""
    return _bridge(gateway, observations, contract)


@decimal_context
def _bridge(gateway, observations, contract, *, trace_estimate_prices=None):
    """Requires already scoped exports and externally attested row-to-attempt binding.
    IDs do not imply physical request identities. Only the declared source rows
    may appear in either file. No automatic model-name aliasing or fee allocation.
    """
    exact(contract, {'project_id','attestation','inventory','prices','usage_keys'})
    project = identity(contract['project_id'])
    if contract['attestation'] != 'caller-reviewed-flat-text-inclusive-provider-cost-complete-inventory':
        raise Invalid('scope attestation required')
    keys = contract['usage_keys']
    exact(keys, {'input','output','read','write'})
    for value in keys.values(): identity(value)
    if len(set(keys.values())) != 4 or 'total' in keys.values():
        raise Invalid('usage bucket mapping overlaps')
    rates = {}
    if not isinstance(contract['prices'], list): raise Invalid('price list required')
    for p in contract['prices']:
        exact(p, {'provider','model','revision','rates'})
        key = tuple(identity(p[k]) for k in ('provider','model','revision'))
        if key in rates: raise Invalid('duplicate price revision')
        rates[key] = p['rates']
    gidx, tidx = index(gateway), index(observations)
    inv, gs, ts, issues, seen_g, seen_t = [], [], [], [], set(), set()
    if not isinstance(contract['inventory'], list) or not contract['inventory']:
        raise Invalid('nonempty inventory required')
    physical, attempt_ids = set(), set()
    for i in contract['inventory']:
        exact(i, {'attempt','provider','account','request','model','revision', 'gateway_id','observation_id','trace_id','gateway_model','langfuse_model','zero_cost_verified'})
        for k,v in i.items():
            if k != 'zero_cost_verified': identity(v)
        if type(i['zero_cost_verified']) is not bool: raise Invalid('zero-cost flag must be boolean')
        gid, tid = i['gateway_id'], i['observation_id']
        if gid in seen_g or tid in seen_t: raise Invalid('native row reused across attempts')
        seen_g.add(gid); seen_t.add(tid)
        item = {k:i[k] for k in ('attempt','provider','account','request','model','revision')}
        physical_id = tuple(item[k] for k in ('provider','account','request'))
        if item['attempt'] in attempt_ids or physical_id in physical:
            raise Invalid('duplicate inventory identity')
        attempt_ids.add(item['attempt']); physical.add(physical_id)
        inv.append(item)
        try:
            if gid not in gidx or tid not in tidx: raise Invalid('native attempt coverage missing')
            g,t = gidx[gid],tidx[tid]
            if g.get('model') != i['gateway_model'] or t.get('provided_model_name') != i['langfuse_model']:
                raise Invalid('native model mismatch')
            if t.get('project_id') != project or t.get('trace_id') != i['trace_id']:
                raise Invalid('trace/project mismatch')
            if t.get('type') != 'GENERATION' or not isinstance(t.get('end_time'),str) or not t['end_time']:
                raise Invalid('completed generation required')
            try:
                start,end=(datetime.fromisoformat(t[k].replace('Z','+00:00')) for k in ('start_time','end_time'))
                if start.utcoffset() is None or end.utcoffset() is None or start>end: raise ValueError()
            except (KeyError,ValueError,TypeError,AttributeError):
                raise Invalid('invalid observation timing') from None
            if g.get('call_type') not in ('completion','acompletion') or g.get('status') not in ('success','failure') or g.get('cache_hit') is not False:
                raise Invalid('unsupported call/status or gateway response-cache hit/unknown')
            if g.get('zero_cost_diagnostic') is not None or g.get('response_cost_failure_debug_info') not in (None,{}):
                raise Invalid('gateway pricing diagnostic')
            md=g.get('metadata')
            if not isinstance(md,dict): raise Invalid('gateway usage metadata missing')
            u=md.get('usage_object')
            if not isinstance(u,dict): raise Invalid('raw gateway usage missing')
            if set(u)-{'prompt_tokens','completion_tokens','total_tokens','prompt_tokens_details','completion_tokens_details','cache_read_input_tokens','cache_creation_input_tokens'}:
                raise Invalid('unsupported raw usage fields')
            # Unsupported usage categories must be excluded by explicit attestation;
            # reject extra raw detail buckets even if their numerical value is zero.
            for field,allowed in [('prompt_tokens_details',{'cached_tokens','cache_write_tokens','cache_creation_tokens'}),('completion_tokens_details',set())]:
                if field in u and (not isinstance(u[field],dict) or set(u[field])-allowed):
                    raise Invalid('unsupported raw usage details')
            read,write=cache_counts(u)
            inp,out=count(u.get('prompt_tokens')),count(u.get('completion_tokens'))
            if read+write>inp: raise Invalid('overlapping gateway cache buckets')
            for k,v in [('prompt_tokens',inp),('completion_tokens',out),('total_tokens',inp+out)]:
                if count(g.get(k)) != v: raise Invalid('gateway usage total mismatch')
            if 'total_tokens' in u and count(u['total_tokens'])!=inp+out: raise Invalid('raw total mismatch')
            ub=t.get('usage_details')
            if not isinstance(ub,dict) or set(ub)!=set(keys.values())|{'total'}: raise Invalid('unsupported or missing trace usage bucket')
            b={k:count(ub[v]) for k,v in keys.items()}
            if count(ub['total'])!=sum(b.values()): raise Invalid('trace usage total mismatch')
            gc,tc=money(g.get('response_cost')),money(t.get('total_cost'))
            if (gc==0 or tc==0) and not i['zero_cost_verified']: raise Invalid('zero cost unverified')
            cb=g.get('cost_breakdown')
            if not isinstance(cb,dict): raise Invalid('gateway cost breakdown missing')
            if set(cb)-{'input_cost','output_cost','tool_usage_cost','total_cost','cache_read_cost','cache_creation_cost','reasoning_cost'}:
                raise Invalid('unsupported gateway cost breakdown fields')
            if money(cb.get('total_cost'))!=gc or money(cb.get('tool_usage_cost'))!=0 or money(cb.get('input_cost'))+money(cb.get('output_cost'))!=gc:
                raise Invalid('gateway cost breakdown mismatch or tool charges')
            for k,limit in [('cache_read_cost','input_cost'),('cache_creation_cost','input_cost'),('reasoning_cost','output_cost')]:
                if cb.get(k) is not None and money(cb[k])>money(cb[limit]): raise Invalid('gateway subset cost exceeds parent')
            cd=t.get('cost_details')
            if not isinstance(cd,dict) or set(cd)!=set(keys.values())|{'total'}: raise Invalid('unsupported or missing trace cost bucket')
            if money(cd['total'])!=tc or sum((money(cd[v]) for v in keys.values()),Decimal(0))!=tc:
                raise Invalid('trace cost breakdown mismatch')
            if b != {'input':inp-read-write,'output':out,'read':read,'write':write}:
                raise Invalid('cross-source usage mismatch')
            key = (i['provider'],i['model'],i['revision'])
            p=rates.get(key)
            tp=p if trace_estimate_prices is None else trace_estimate_prices.get(key)
            exact(p, {'input','output','read','write'}); exact(tp, {'input','output','read','write'})
            expected={k:Decimal(b[k])*money(p[k])/Decimal(1000000) for k in b}
            trace_expected={k:Decimal(b[k])*money(tp[k])/Decimal(1000000) for k in b}
            if any(money(cd[keys[k]])!=trace_expected[k] for k in b): raise Invalid('trace bucket pricing mismatch')
            if trace_estimate_prices is not None and money(cb.get('reasoning_cost', '0') or '0')!=0:
                raise Invalid('unsupported reasoning charge')
            if money(cb['input_cost'])!=expected['input']+expected['read']+expected['write'] or money(cb['output_cost'])!=expected['output']:
                raise Invalid('gateway bucket pricing mismatch')
            for k,part in [('cache_read_cost','read'),('cache_creation_cost','write')]:
                if cb.get(k) is not None and money(cb[k])!=expected[part]: raise Invalid('gateway cache subset pricing mismatch')
            gs.append(dict(item,row_id=gid,basis='provider_flat_text_usd',usage=u,cost=gc))
            ts.append(dict(item,row_id=tid,basis='provider_flat_text_usd',buckets=b,cost=tc))
        except Invalid as e:
            issues.append({'attempt':i['attempt'],'code':str(e)})
    if set(gidx)-seen_g or set(tidx)-seen_t: issues.append({'code':'unmapped native rows'})
    if issues:
        return {'status':'blocked','provider_total_usd':None,'issues':issues,'scope':'native schema subset; caller-attested scope'}
    if trace_estimate_prices is not None:
        # These are two validated *estimates*, not two actual provider charges.
        # Neither is promoted to a reconciled expenditure or used as a tariff bound.
        records=[{'attempt':a['attempt'],'buckets':t['buckets'],
                  'gateway_estimate_usd':str(g['cost']), 'trace_estimate_usd':str(t['cost'])}
                 for a,g,t in zip(inv,gs,ts)]
        return {'status':'usage_reconciled_estimates_only','provider_total_usd':None,
                'reconciled_attempts':len(records),'expected_attempts':len(inv),
                'records':records,'issues':[],
                'scope':'caller-attested inventory; independently checked logged estimates; no actual charge asserted'}
    return reconcile(inv,gs,ts,rates)


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--gateway',required=True); p.add_argument('--observations',required=True); p.add_argument('--contract',required=True)
    args=p.parse_args(argv)
    try:
        g,gr=load_jsonl(args.gateway); t,tr=load_jsonl(args.observations)
        with open(args.contract,'rb') as f: raw=f.read(MAX_BYTES+1)
        if len(raw)>MAX_BYTES: raise Invalid('contract size limit exceeded')
        result=bridge(g,t,decode(raw))
        result['receipts']={'gateway':gr,'observations':tr,'contract':{'sha256':hashlib.sha256(raw).hexdigest(),'bytes':len(raw)}}
    except (Invalid,ValueError,TypeError,KeyError,OSError,RecursionError):
        # Do not echo raw records, arbitrary paths or secret-bearing parsing details.
        print(json.dumps({'status':'blocked','provider_total_usd':None,'issues':[{'code':'invalid input or contract'}]}))
        return 2
    print(json.dumps(result,indent=2))
    return 0 if result['status']=='reconciled_supplied_inventory' else 2

if __name__=='__main__': raise SystemExit(main())
