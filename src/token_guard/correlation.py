"""Compile a reviewed independent attempt journal into native reconciliation evidence.
No fuzzy identity inference, network access, or dispatch. Inputs must be scoped.
"""
from copy import deepcopy
from .core import Invalid, exact, identity, fingerprint
from .native_bridge import index, load_jsonl, decode, MAX_BYTES

PHYSICAL={'attempt','provider','account','request','model','revision','trace_id','zero_cost_verified'}
EVIDENCE={'policy','task','attempt','runtime_sha256','label_revision','verifier','overhead','terminal','outcome'}
STATIC={'native','trace_estimate_prices','tariff_bindings','tariffs','tasks','baseline','candidate','minimum_savings','scope_reference','minimum_verified_successes'}
ATTESTATION='caller-reviewed-unique-physical-attempt-correlation-complete-journal'

class CorrelationError(Invalid):
    """Static safe diagnostic, never includes source values."""


def _path(p):
    if not isinstance(p,list) or not 1<=len(p)<=5:raise CorrelationError('invalid correlation path')
    for k in p:identity(k)
    if p!=['id'] and not (p[0]=='metadata' and len(p)>=2):raise CorrelationError('correlation path must be id or metadata key')
    return p


def _at(row,path):
    value=row
    for k in path:
        if not isinstance(value,dict) or k not in value:raise CorrelationError('missing correlation field')
        value=value[k]
    return identity(value)


def _correlations(rows,path):
    idx=index(rows);out={}
    for row in idx.values():
        key=_at(row,path)
        if key in out:raise CorrelationError('duplicate correlation in native rows')
        out[key]=row
    return out


def _model_key(row):return tuple(identity(row[k]) for k in ('provider','model','revision'))


def compile_contract(gateway,observations,template,journal,binding):
    exact(template,STATIC); exact(template['native'],{'project_id','attestation','prices','usage_keys'})
    exact(binding,{'reference','attestation','gateway_path','observation_path','model_aliases'})
    identity(binding['reference'])
    if binding['attestation']!=ATTESTATION:raise CorrelationError('physical correlation attestation required')
    gp,tp=_path(binding['gateway_path']),_path(binding['observation_path'])
    if not isinstance(binding['model_aliases'],list):raise CorrelationError('alias list required')
    aliases={}
    for row in binding['model_aliases']:
        exact(row,{'provider','model','revision','gateway_model','langfuse_model'});k=_model_key(row)
        if k in aliases:raise CorrelationError('duplicate model alias')
        aliases[k]=(identity(row['gateway_model']),identity(row['langfuse_model']))
    if not isinstance(journal,list) or not journal or len(journal)>100_000:raise CorrelationError('nonempty bounded journal required')
    js={}; physical=set();used=set()
    for row in journal:
        exact(row,{'physical','evidence','gateway_status'});p,e=row['physical'],row['evidence'];exact(p,PHYSICAL);exact(e,EVIDENCE)
        a=identity(p['attempt']);k=tuple(identity(p[x]) for x in ('provider','account','request'))
        if a in js or k in physical:raise CorrelationError('duplicate journal attempt or physical identity')
        if row['gateway_status'] not in ('success','failure'):raise CorrelationError('invalid journal gateway status')
        if type(p['zero_cost_verified']) is not bool:raise CorrelationError('invalid zero-cost attestation')
        identity(p['trace_id']);used.add(_model_key(p));js[a]=row;physical.add(k)
    if set(aliases)!=used:raise CorrelationError('model alias coverage mismatch')
    gs,ts=_correlations(gateway,gp),_correlations(observations,tp)
    if set(gs)!=set(js) or set(ts)!=set(js):raise CorrelationError('correlation population mismatch')
    contract=deepcopy(template);inventory=[];evidence=[]
    # Canonical order independent of source export order. Alias values come from
    # reviewed static mapping, not from the rows being checked.
    for a,row in sorted(js.items()):
        p,e=row['physical'],row['evidence'];g,t=gs[a],ts[a]
        gm,tm=aliases[_model_key(p)]
        if g.get('status')!=row['gateway_status']:raise CorrelationError('gateway status differs from journal')
        if g.get('model')!=gm or t.get('provided_model_name')!=tm:raise CorrelationError('model differs from reviewed alias')
        if t.get('trace_id')!=p['trace_id'] or t.get('project_id')!=template['native']['project_id']:raise CorrelationError('trace or project differs from journal')
        inventory.append(deepcopy(p)|{'gateway_id':g['id'],'observation_id':t['id'],'gateway_model':gm,'langfuse_model':tm})
        evidence.append(deepcopy(e)|{'id':a})
    contract['native']['inventory']=inventory;contract['attempt_evidence']=evidence
    return contract,{'physical_attempts':len(js),'gateway_rows_bound':len(gs),'observation_rows_bound':len(ts),'reviewed_aliases':len(aliases),'explicit_native_row_id_bindings_generated':2*len(js),'reference':binding['reference']}
