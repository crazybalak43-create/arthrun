"""Offline supplementary assurance for an Arthrun Langfuse-import bundle.
Caller-supplied evidence is not authenticated; never authorizes deployment.
"""
from collections import Counter, defaultdict
from decimal import Decimal as D
import argparse
import json
from pathlib import Path
from .core import Event, Price, Usage, Invalid, fingerprint, money, identity, count, decimal_context
from .evaluate import validate_manifest


def require(ok, msg):
    if not ok:
        raise Invalid(msg)


def unique(rows, key):
    require(isinstance(rows, list), 'expected evidence list')
    out = {}
    for r in rows:
        k = key(r)
        require(k not in out, 'duplicate evidence identity')
        out[k] = r
    return out


def digest(s):
    require(isinstance(s, str) and len(s)==64 and all(c in '0123456789abcdef' for c in s), 'invalid SHA256')
    return s


class Audit:
    def __init__(self, bundle, side):
        self.m = bundle['manifest']; validate_manifest(self.m)
        self.events = [Event.from_dict(r) for r in bundle['events']]
        self.ev = unique([e.to_dict() for e in self.events], lambda r:r['event_id'])
        h = fingerprint(self.m)
        self.rows = defaultdict(list)
        for e in self.events:
            require(e.manifest_sha256==h and e.task in self.m['tasks'] and e.policy in self.m['policies'] and e.workflow==self.m['workflow'] and e.verifier==self.m['verifier'] and e.synthetic==self.m['synthetic'], 'event outside manifest')
            self.rows[e.policy,e.task].append(e)
        self.s = side
        require(type(side['schema']) is int and side['schema']==1, 'sidecar schema')
        self.base = side['baseline']; self.cand = side['candidate']
        require(self.base!=self.cand and set(self.m['policies'])=={self.base,self.cand}, 'exactly two declared policies required')
        self.tasks = set(self.m['tasks'])

    def trials(self):
        # Expected logical-task x trial identities are independent of observed rows.
        spec = unique(self.s['expected_trials'], lambda r:(identity(r['logical_task']),count(r['trial'])))
        mapping = unique(self.s['trial_mapping'], lambda r:identity(r['task']))
        require(set(mapping)==self.tasks, 'trial mapping coverage mismatch')
        observed = unique(list(mapping.values()), lambda r:(identity(r['logical_task']),count(r['trial'])))
        require(set(observed)==set(spec) and bool(spec), 'missing or extra planned trial')
        logical_hashes=defaultdict(set)
        for key,r in observed.items():
            logical_hashes[key[0]].add(digest(spec[key]['input_sha256']))
            require(self.m['tasks'][r['task']]==digest(spec[key]['input_sha256']), 'trial input mismatch')
        require(all(len(v)==1 for v in logical_hashes.values()), 'repeated trial input changed')
        for p in (self.base,self.cand):
            for t in self.tasks:
                rows = sorted(self.rows[p,t],key=lambda e:e.attempt)
                require(bool(rows) and [e.attempt for e in rows]==list(range(len(rows))), 'missing or noncontiguous attempts')
                require(rows[-1].terminal and rows[-1].verification in ('passed','failed') and not any(e.terminal for e in rows[:-1]), 'incomplete trial outcome')
        return {'trials':len(spec),'logical_tasks':len({k[0] for k in spec}), 'execution_rows':len(self.events)}

    def snapshots(self):
        def index(rows):
            def key(r):
                require(r['kind'] in ('observation','score'), 'unsupported snapshot kind')
                return identity(r['project']),r['kind'],identity(r['id'])
            out=unique(rows,key)
            for r in out.values(): digest(r['sha256'])
            return out
        require(self.s['snapshot_scope_attested'] is True, 'identical immutable export scope not attested')
        a=index(self.s['snapshot_before']); b=index(self.s['snapshot_after'])
        require(bool(a), 'empty reference snapshot')
        missing=set(a)-set(b); added=set(b)-set(a); changed={k for k in set(a)&set(b) if a[k]['sha256']!=b[k]['sha256']}
        return {'missing':len(missing),'added':len(added),'changed':len(changed),'_block':bool(missing or added or changed)}

    def charges(self):
        require(self.s['charge_coverage_attested'] is True,'complete provider charge coverage not attested')
        rows=unique(self.s['charges'],lambda r:identity(r['observation_id']))
        by_event=defaultdict(list)
        for r in rows.values():
            require(r['event_id'] in self.ev,'charge references unknown event')
            identity(r['provider']); identity(r['account']); identity(r['request_id'])
            if r['cost'] is not None: money(r['cost'])
            by_event[r['event_id']].append(r)
        require(set(by_event)==set(self.ev),'charge coverage missing for event')
        return rows,by_event

    def duplicates(self):
        rows,by_event=self.charges()
        keys=Counter((r['provider'],r['account'],r['request_id']) for r in rows.values())
        dup=sum(v-1 for v in keys.values() if v>1)
        return {'observations':len(rows),'duplicate_charge_candidates':dup,'_block':bool(dup)}

    def pricing(self):
        rows,by_event=self.charges()
        cards=unique(self.s['price_cards'],lambda r:(identity(r['provider']),identity(r['account']),identity(r['model']),identity(r['revision'])))
        mismatch=unknown=0
        for r in rows.values():
            card=cards.get((r['provider'],r['account'],r['model'],r['price_revision']))
            if card is None or r['usage'] is None or r['cost'] is None or card['scope']!='input_including_cache_output_only' or card['price_attested'] is not True:
                unknown+=1; continue
            u=Usage(**r['usage'])
            if u.cached_tokens is None: unknown+=1; continue
            p=Price(r['model'],r['price_revision'],card['input_per_million'],card['output_per_million'],card['cached_per_million'])
            mismatch+=p.cost(u)!=money(r['cost'])
        # Check the independently supplied charge lines against imported attempt totals.
        for id,rr in by_event.items():
            e=self.ev[id]
            if e['provider_cost'] is None or any(r['cost'] is None for r in rr): unknown+=1
            else: mismatch+=sum((money(r['cost']) for r in rr),D(0))!=money(e['provider_cost'])
        return {'mismatches':mismatch,'unknown_checks':unknown,'_block':bool(mismatch),'_unknown':bool(unknown)}

    def invoice(self):
        rows,_=self.charges()
        require(not self.duplicates()['_block'],'duplicate charges prevent reconciliation')
        require(self.s['invoice_scope_attested'] is True,'complete matched USD invoice scope not attested')
        key=lambda r:(identity(r['provider']),identity(r['account']),identity(r['request_id']))
        charges=unique(list(rows.values()),key)
        allocations=unique(self.s['invoice_allocations'],key)
        require(set(allocations)==set(charges),'invoice allocation coverage mismatch')
        invoices=unique(self.s['invoices'],lambda r:identity(r['invoice_id']))
        require(bool(invoices),'no invoice evidence')
        totals=defaultdict(lambda:D(0)); discrepancies=0; unknown=0
        for k,r in allocations.items():
            inv=invoices.get(r['invoice_id']); require(inv is not None and inv['currency']=='USD' and inv['provider']==k[0] and inv['account']==k[1],'invoice scope mismatch')
            v=money(r['amount']); totals[r['invoice_id']]+=v
            if charges[k]['cost'] is None: unknown+=1
            else: discrepancies+=v!=money(charges[k]['cost'])
        for id,r in invoices.items():
            require(id in totals,'unallocated invoice')
            discrepancies+=totals[id]!=money(r['total'])
        return {'invoice_count':len(invoices),'discrepancies':discrepancies,'unknown':unknown,'_block':bool(discrepancies),'_unknown':bool(unknown),'scope':'caller-attested USD allocations, not invoice authentication'}

    def critical(self):
        self.trials()
        rules=unique(self.s['critical_rubrics'],lambda r:identity(r['rubric']))
        require(bool(rules),'no critical rubric requirements')
        for r in rules.values(): identity(r['revision'])
        rows=unique(self.s['critical_scores'],lambda r:(identity(r['task']),identity(r['policy']),identity(r['rubric'])))
        expected={(t,p,k) for t in self.tasks for p in (self.base,self.cand) for k in rules}
        require(set(rows)==expected,'critical score coverage mismatch')
        regressions=failed=unknown=0
        for t in self.tasks:
            for k,r in rules.items():
                a,b=(rows[t,p,k] for p in (self.base,self.cand))
                for s,p in ((a,self.base),(b,self.cand)):
                    require(s['revision']==r['revision'] and s['event_id']==max(self.rows[p,t],key=lambda e:e.attempt).event_id,'rubric revision or terminal event mismatch')
                if type(a['passed']) is not bool or type(b['passed']) is not bool: unknown+=1; continue
                regressions+=a['passed'] and not b['passed']; failed+=not b['passed']
        return {'paired_rubrics':len(self.tasks)*len(rules),'regressions':regressions,'candidate_failures':failed,'unknown':unknown,'_block':bool(failed),'_unknown':bool(unknown)}

    def latency(self):
        self.trials()
        require(self.s['latency_scope_attested'] is True,'end-to-end timing scope not attested')
        rows=unique(self.s['latencies'],lambda r:(identity(r['task']),identity(r['policy'])))
        require(set(rows)=={(t,p) for t in self.tasks for p in (self.base,self.cand)},'latency coverage mismatch')
        limit=count(self.s['latency_slo_ms']); max_delta=count(self.s['max_latency_regression_ms'])
        require(limit>0,'invalid SLO')
        breaches=regressions=0; worst=0
        for t in self.tasks:
            a,b=(count(rows[t,p]['elapsed_ms']) for p in (self.base,self.cand))
            breaches+=b>limit; regressions+=b-a>max_delta; worst=max(worst,b)
        return {'candidate_slo_breaches':breaches,'paired_regressions':regressions,'candidate_max_ms':worst,'_block':bool(breaches or regressions)}

    def group_sensitivity(self):
        self.trials()
        require(len({(e.usage_evidence,e.cost_evidence) for e in self.events})==1,'mixed evidence requires separate comparisons')
        require(self.s['group_scope_attested'] is True,'source group mapping not attested')
        require(not self.duplicates()['_block'],'duplicate charges prevent group cost analysis')
        require(not self.pricing()['_block'] and not self.pricing()['_unknown'],'price evidence incomplete or inconsistent')
        groups=self.s['groups']; require(set(groups)==self.tasks,'source group coverage mismatch')
        vals=defaultdict(lambda:[D(0),D(0)])
        for t in self.tasks:
            g=identity(groups[t]); a,b=(self.rows[p,t] for p in (self.base,self.cand))
            require(max(a,key=lambda e:e.attempt).verification==max(b,key=lambda e:e.attempt).verification,'paired terminal quality mismatch')
            for j,rr in enumerate((a,b)): vals[g][j]+=sum((e.fully_loaded() for e in rr),D(0))
        # Repeated trials of a logical task must not be treated as independent groups.
        trial_groups=defaultdict(set)
        for r in self.s['trial_mapping']: trial_groups[r['logical_task']].add(groups[r['task']])
        require(all(len(g)==1 for g in trial_groups.values()),'repeated trials split across groups')
        require(len(vals)>=2,'at least two source groups required')
        A,B=(sum((v[j] for v in vals.values()),D(0)) for j in (0,1))
        require(A>0 and all(A-v[0]>0 for v in vals.values()),'zero comparison denominator')
        target=money(self.s['savings_target']); require(target<=1,'invalid savings fraction')
        full=(A-B)/A; leave=[(A-v[0]-B+v[1])/(A-v[0]) for v in vals.values()]
        return {'groups':len(vals),'full_savings_fraction':str(full),'worst_leave_one_group_out':str(min(leave)),'best_leave_one_group_out':str(max(leave)),'_block':min([full]+leave)<target,'interpretation':'finite observed groups, not a confidence interval'}

    def leakage(self):
        self.trials()
        require(self.s['group_scope_attested'] is True,'source group mapping not attested')
        require(self.s['development_scope_attested'] is True,'complete development inventory not attested')
        groups=self.s['groups']; require(set(groups)==self.tasks,'source group coverage mismatch')
        dev=self.s['development_inventory']; require(isinstance(dev,list),'development inventory must be list')
        dg={identity(r['group']) for r in dev}; dh={digest(r['input_sha256']) for r in dev}
        overlaps=sum(groups[t] in dg or self.m['tasks'][t] in dh for t in self.tasks)
        return {'evaluation_trials_overlapping_development':overlaps,'_block':bool(overlaps),'scope':'exact input hashes or declared groups; semantic leakage not detected'}

    def bounded_missing(self):
        self.trials()
        require(len({(e.usage_evidence,e.cost_evidence) for e in self.events})==1,'mixed evidence requires separate comparisons')
        require(not self.duplicates()['_block'],'duplicate charges prevent cost bounds')
        require(self.s['bound_scope_attested'] is True,'cost intervals not attested complete and nonoverlapping')
        rows,by_event=self.charges(); bounds=self.s['missing_charge_bounds']
        missing={k for k,r in rows.items() if r['cost'] is None}
        require(set(bounds)==missing,'missing charge bounds coverage mismatch')
        totals={p:[D(0),D(0)] for p in (self.base,self.cand)}
        for id,rr in by_event.items():
            e=self.ev[id]; overhead=e['overhead']; require(all(v is not None for v in overhead.values()),'unknown overhead; use separate bounded overhead gate')
            lo=hi=sum((money(v) for v in overhead.values()),D(0)); charge_lo=charge_hi=D(0)
            for r in rr:
                if r['cost'] is None:
                    z=bounds[r['observation_id']]; a,b=money(z['lower']),money(z['upper']); require(a<=b,'invalid bounds')
                else: a=b=money(r['cost'])
                charge_lo+=a; charge_hi+=b
            if e['provider_cost'] is not None:
                actual=money(e['provider_cost']); require(charge_lo<=actual<=charge_hi,'imported total outside charge bounds'); charge_lo=charge_hi=actual
            totals[e['policy']][0]+=lo+charge_lo; totals[e['policy']][1]+=hi+charge_hi
        a,A=totals[self.base]; b,B=totals[self.cand]; require(a>0,'baseline cost may be zero')
        # no quality credit for cheaper failures
        require(all(max(self.rows[self.base,t],key=lambda e:e.attempt).verification==max(self.rows[self.cand,t],key=lambda e:e.attempt).verification for t in self.tasks),'paired terminal quality mismatch')
        target=money(self.s['savings_target']); require(target<=1,'invalid savings fraction')
        low=(a-B)/a; high=(A-b)/A
        return {'unknown_charge_count':len(missing),'savings_lower':str(low),'savings_upper':str(high),'conditional_decision':'pass' if low>=target else 'fail' if high<target else 'abstain','_block':high<target,'_unknown':low<target<=high,'scope':'conditional on supplied provider bounds and exact overhead; not deployment approval'}


FEATURES=('trials','snapshots','duplicates','pricing','invoice','critical','latency','group_sensitivity','leakage','bounded_missing')

@decimal_context
def audit(bundle,side):
    a=Audit(bundle,side); results={}
    for name in FEATURES:
        try:
            r=getattr(a,name)(); block=r.pop('_block',False); unknown=r.pop('_unknown',False)
            results[name]={'status':'blocked' if block else 'unknown' if unknown else 'check_passed',**r}
        except (Invalid,KeyError,TypeError,ValueError,AttributeError,ArithmeticError) as ex:
            results[name]={'status':'unknown','reason':str(ex) if isinstance(ex,Invalid) else 'missing or malformed evidence'}
    return {'schema':1,'synthetic':a.m['synthetic'],'manifest_sha256':fingerprint(a.m),'checks':results,'deployment_authorized':False,'interpretation':'supplemental diagnostics only; evidence authenticity and quality certification remain external'}


def main():
    from .native_bridge import load_json
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('bundle');p.add_argument('sidecar');args=p.parse_args()
    try: r=audit(*(load_json(f) for f in (args.bundle,args.sidecar)))
    except (Invalid,KeyError,TypeError,ValueError,AttributeError,ArithmeticError,OSError,RecursionError) as ex:
        print(json.dumps({'status':'invalid_input','deployment_authorized':False}));return 2
    print(json.dumps(r,indent=2));return 0 if all(c['status']=='check_passed' for c in r['checks'].values()) else 2

if __name__=='__main__': raise SystemExit(main())
