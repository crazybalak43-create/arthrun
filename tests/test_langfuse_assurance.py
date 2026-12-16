import copy, random, unittest
from decimal import Decimal as D
from token_guard.core import Event, fingerprint
from token_guard.evaluate import compare
from token_guard.langfuse_assurance import audit, FEATURES


def fixture(seed=0):
    rng=random.Random(seed)
    m=dict(schema=1,workflow='w',dataset_revision='d',verifier='v',execution_revision='r',synthetic=True,tasks={},policies={p:dict(revision='r',description=p) for p in ('base','new')})
    s=dict(schema=1,baseline='base',candidate='new',expected_trials=[],trial_mapping=[],snapshot_scope_attested=True,snapshot_before=[],snapshot_after=[],charge_coverage_attested=True,charges=[],price_cards=[dict(provider='p',account='a',model='m',revision='r',scope='input_including_cache_output_only',price_attested=True,input_per_million='1000',output_per_million='0',cached_per_million='1000')],invoice_scope_attested=True,invoice_allocations=[],invoices=[],critical_rubrics=[dict(rubric='accuracy',revision='v1'),dict(rubric='safety',revision='v1')],critical_scores=[],latency_scope_attested=True,latencies=[],latency_slo_ms=1000,max_latency_regression_ms=50,group_scope_attested=True,groups={},development_scope_attested=True,development_inventory=[dict(group='dev',input_sha256=fingerprint('development'))],bound_scope_attested=True,missing_charge_bounds={},savings_target='0.01')
    for i in range(4):
        for j in range(2):
            t=f't{i}-{j}'; h=fingerprint(f'input{i}');m['tasks'][t]=h;s['expected_trials'].append(dict(logical_task=f't{i}',trial=j,input_sha256=h));s['trial_mapping'].append(dict(task=t,logical_task=f't{i}',trial=j));s['groups'][t]=f'g{i}'
    h=fingerprint(m); events=[]
    for t in m['tasks']:
        tokens=rng.randrange(100,201)
        for p in m['policies']:
            n=tokens if p=='base' else tokens-30; cost=str(D(n)/1000); eid=p+'-'+t;u=dict(input_tokens=n,output_tokens=0,cached_tokens=0)
            events.append(Event.from_dict(dict(event_id=eid,manifest_sha256=h,workflow='w',policy=p,task=t,attempt=0,model='m',usage=u,usage_evidence='estimate',cost_evidence='estimate',price_revision=None,provider_cost=cost,overhead=dict(verification='0.005',human='0',tools='0',infrastructure='0'),verification='passed',verifier='v',terminal=True,synthetic=True)).to_dict())
            s['charges'].append(dict(observation_id=eid, event_id=eid, provider='p',account='a',request_id=eid,cost=cost,model='m',price_revision='r',usage=u.copy()))
            s['invoice_allocations'].append(dict(provider='p',account='a',request_id=eid,invoice_id='inv',amount=cost))
            s['snapshot_before'].append(dict(project='pr',kind='observation',id=eid,sha256=fingerprint(events[-1])))
            for r in s['critical_rubrics']:s['critical_scores'].append(dict(task=t,policy=p,rubric=r['rubric'],revision=r['revision'],event_id=eid,passed=True))
            s['latencies'].append(dict(task=t,policy=p,elapsed_ms=500 if p=='base' else 490))
    s['snapshot_after']=copy.deepcopy(s['snapshot_before']);s['invoices']=[dict(invoice_id='inv',provider='p',account='a',currency='USD',total=str(sum(D(x['amount']) for x in s['invoice_allocations'])))]
    return dict(manifest=m,events=events,prices=[]),s


def inject(name,b,s,seed=0):
    rng=random.Random(seed); i=rng.randrange(len(b['events'])); t=rng.choice(list(b['manifest']['tasks']))
    if name=='trials': s['expected_trials'].pop(rng.randrange(len(s['expected_trials'])))
    elif name=='snapshots': s['snapshot_after'][i]['sha256']='0'*64
    elif name=='duplicates': s['charges'][i]['request_id']=s['charges'][(i+1)%len(s['charges'])]['request_id']
    elif name=='pricing': s['charges'][i]['usage']['input_tokens']+=rng.randrange(1,50)
    elif name=='invoice': s['invoices'][0]['total']=str(D(s['invoices'][0]['total'])+D('.001'))
    elif name=='critical': next(r for r in s['critical_scores'] if r['task']==t and r['policy']=='new')['passed']=False
    elif name=='latency': next(r for r in s['latencies'] if r['task']==t and r['policy']=='new')['elapsed_ms']=1100
    elif name=='group_sensitivity':
        # One group accounts for all savings; three others get more expensive.
        for e,c in zip(b['events'],s['charges']):
            if e['policy']=='new':
                n=1 if s['groups'][e['task']]=='g0' else next(x['usage']['input_tokens'] for x in b['events'] if x['task']==e['task'] and x['policy']=='base')+10
                for x in (e,c):x['usage']['input_tokens']=n
                e['provider_cost']=c['cost']=str(D(n)/1000)
    elif name=='leakage': s['development_inventory'].append(dict(group='other',input_sha256=b['manifest']['tasks'][t]))
    elif name=='bounded_missing':
        # An unobserved expensive candidate request makes the savings range straddle target.
        e=next(e for e in b['events'] if e['task']==t and e['policy']=='new');c=next(c for c in s['charges'] if c['event_id']==e['event_id']);e['provider_cost']=c['cost']=None;s['missing_charge_bounds'][c['observation_id']]=dict(lower='0',upper='1')
    else: raise AssertionError(name)

class AssuranceTests(unittest.TestCase):
    def test_clean(self):
        b,s=fixture();r=audit(b,s);self.assertFalse(r['deployment_authorized']);self.assertEqual({k:v['status'] for k,v in r['checks'].items()},dict.fromkeys(FEATURES,'check_passed'))
    def test_original_evaluator_compatible(self):
        b,s=fixture(); r=compare(b['manifest'],[Event.from_dict(e) for e in b['events']],{});self.assertEqual(r['policies']['base']['tasks'],8);self.assertEqual(r['policies']['new']['verified_successes'],8)
    def test_all_faults(self):
        for name in FEATURES:
            with self.subTest(name=name):
                b,s=fixture();inject(name,b,s); self.assertNotEqual(audit(b,s)['checks'][name]['status'],'check_passed')
    def test_repeat_trial_input_drift(self):
        b,s=fixture();s['expected_trials'][0]['input_sha256']='0'*64;self.assertEqual(audit(b,s)['checks']['trials']['status'],'unknown')
    def test_duplicate_snapshot_id(self):
        b,s=fixture();s['snapshot_after'].append(s['snapshot_after'][0]);self.assertEqual(audit(b,s)['checks']['snapshots']['status'],'unknown')
    def test_missing_snapshot_scope(self):
        b,s=fixture();s['snapshot_scope_attested']=False;self.assertEqual(audit(b,s)['checks']['snapshots']['status'],'unknown')
    def test_same_request_different_account_not_duplicate(self):
        b,s=fixture();s['charges'][0]['request_id']=s['charges'][1]['request_id'];s['charges'][0]['account']='other';self.assertEqual(audit(b,s)['checks']['duplicates']['status'],'check_passed')
    def test_unknown_cache(self):
        b,s=fixture();s['charges'][0]['usage']['cached_tokens']=None;self.assertEqual(audit(b,s)['checks']['pricing']['status'],'unknown')
    def test_unsupported_price_scope(self):
        b,s=fixture();s['price_cards'][0]['scope']='tiered';self.assertEqual(audit(b,s)['checks']['pricing']['status'],'unknown')
    def test_missing_invoice_charge(self):
        b,s=fixture();s['invoice_allocations'].pop();self.assertEqual(audit(b,s)['checks']['invoice']['status'],'unknown')
    def test_invoice_wrong_currency(self):
        b,s=fixture();s['invoices'][0]['currency']='EUR';self.assertEqual(audit(b,s)['checks']['invoice']['status'],'unknown')
    def test_critical_revision(self):
        b,s=fixture();s['critical_scores'][0]['revision']='other';self.assertEqual(audit(b,s)['checks']['critical']['status'],'unknown')
    def test_critical_missing(self):
        b,s=fixture();s['critical_scores'].pop();self.assertEqual(audit(b,s)['checks']['critical']['status'],'unknown')
    def test_latency_delta(self):
        b,s=fixture();next(x for x in s['latencies'] if x['policy']=='new')['elapsed_ms']=551;self.assertEqual(audit(b,s)['checks']['latency']['paired_regressions'],1)
    def test_repeated_group_split(self):
        b,s=fixture();s['groups']['t0-0']='another';self.assertEqual(audit(b,s)['checks']['group_sensitivity']['status'],'unknown')
    def test_group_sensitivity(self):
        b,s=fixture();inject('group_sensitivity',b,s);r=audit(b,s)['checks']['group_sensitivity'];self.assertGreater(D(r['full_savings_fraction']),0);self.assertLess(D(r['worst_leave_one_group_out']),0)
    def test_leakage_group(self):
        b,s=fixture();s['development_inventory'].append(dict(group='g0',input_sha256='0'*64));self.assertEqual(audit(b,s)['checks']['leakage']['evaluation_trials_overlapping_development'],2)
    def test_missing_cost_resolvable(self):
        b,s=fixture();e=next(e for e in b['events'] if e['policy']=='new');c=next(c for c in s['charges'] if c['event_id']==e['event_id']);cost=D(c['cost']);e['provider_cost']=c['cost']=None;s['missing_charge_bounds'][c['observation_id']]=dict(lower=str(cost-D('.001')),upper=str(cost+D('.001')));r=audit(b,s)['checks']['bounded_missing'];self.assertEqual(r['conditional_decision'],'pass');self.assertEqual(r['unknown_charge_count'],1)
    def test_missing_cost_no_bounds(self):
        b,s=fixture();inject('bounded_missing',b,s);s['missing_charge_bounds']={};self.assertEqual(audit(b,s)['checks']['bounded_missing']['status'],'unknown')
    def test_missing_cost_interval_reverse(self):
        b,s=fixture();inject('bounded_missing',b,s);next(iter(s['missing_charge_bounds'].values())).update(lower='2',upper='1');self.assertEqual(audit(b,s)['checks']['bounded_missing']['status'],'unknown')
    def test_unknown_quality_no_cost_approval(self):
        b,s=fixture();next(e for e in b['events'] if e['policy']=='new')['verification']='failed';self.assertEqual(audit(b,s)['checks']['bounded_missing']['status'],'unknown')
    def test_missing_overhead(self):
        b,s=fixture();b['events'][0]['overhead']['human']=None;self.assertEqual(audit(b,s)['checks']['bounded_missing']['status'],'unknown')
    def test_mixed_cost_evidence(self):
        b,s=fixture();b['events'][0]['cost_evidence']='modeled_replay';self.assertEqual(audit(b,s)['checks']['group_sensitivity']['status'],'unknown')
    def test_unknown_sidecar(self):
        b,s=fixture();del s['critical_scores'];self.assertEqual(audit(b,s)['checks']['critical']['status'],'unknown')
    def test_snapshot_score_change(self):
        b,s=fixture();r=dict(project='pr',kind='score',id='sc',sha256='0'*64);s['snapshot_before'].append(r);s['snapshot_after'].append(dict(r,sha256='1'*64));self.assertEqual(audit(b,s)['checks']['snapshots']['changed'],1)

class OracleTests(unittest.TestCase):
    def test_missing_charge_endpoint_oracle(self):
        import itertools
        for seed in range(100):
            b,s=fixture(seed); rng=random.Random(seed); selected=rng.sample(b['events'],3)
            for e in selected:
                c=next(c for c in s['charges'] if c['event_id']==e['event_id']);v=D(c['cost']);e['provider_cost']=c['cost']=None;s['missing_charge_bounds'][c['observation_id']]=dict(lower=str(v-D('.010')),upper=str(v+D('.020')))
            values=[]
            for endpoints in itertools.product(('lower','upper'),repeat=3):
                chosen={e['event_id']:D(s['missing_charge_bounds'][e['event_id']][side]) for e,side in zip(selected,endpoints)}
                totals={p:sum((chosen[e['event_id']] if e['event_id'] in chosen else D(e['provider_cost']))+D('.005') for e in b['events'] if e['policy']==p) for p in ('base','new')}
                values.append((totals['base']-totals['new'])/totals['base'])
            r=audit(b,s)['checks']['bounded_missing'];self.assertLess(abs(D(r['savings_lower'])-min(values)),D('1e-26'));self.assertLess(abs(D(r['savings_upper'])-max(values)),D('1e-26'))
    def test_group_leaveout_independent_recompute(self):
        for seed in range(100):
            b,s=fixture(seed); r=audit(b,s)['checks']['group_sensitivity']; vals=[]
            for omit in set(s['groups'].values()):
                totals={p:sum(D(e['provider_cost'])+D('.005') for e in b['events'] if e['policy']==p and s['groups'][e['task']]!=omit) for p in ('base','new')};vals.append((totals['base']-totals['new'])/totals['base'])
            self.assertLess(abs(D(r['worst_leave_one_group_out'])-min(vals)),D('1e-26'));self.assertLess(abs(D(r['best_leave_one_group_out'])-max(vals)),D('1e-26'))

if __name__=='__main__':unittest.main()
