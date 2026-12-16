"""Invented evidence fixtures; no dispatch or optimization."""
import copy
from test_native_tariff import build
from token_guard.correlation import ATTESTATION


def split(gateway, observations, contract):
    template = copy.deepcopy(contract)
    inventory = template['native'].pop('inventory')
    evidence = template.pop('attempt_evidence')
    journal, aliases = [], {}
    for item, ev, g, t in zip(inventory, evidence, gateway, observations):
        physical = {k: item[k] for k in ('attempt','provider','account','request','model','revision','trace_id','zero_cost_verified')}
        journal.append({'physical': physical, 'evidence': {k:v for k,v in ev.items() if k != 'id'}, 'gateway_status':g['status']})
        g.setdefault('metadata', {})['arthrun_attempt'] = item['attempt']
        t.setdefault('metadata', {})['arthrun_attempt'] = item['attempt']
        aliases[item['provider'],item['model'],item['revision']] = {k:item[k] for k in ('provider','model','revision','gateway_model','langfuse_model')}
    binding = dict(reference='invented-correlation', attestation=ATTESTATION,
                   gateway_path=['metadata','arthrun_attempt'], observation_path=['metadata','arthrun_attempt'],
                   model_aliases=list(aliases.values()))
    return gateway, observations, template, journal, binding


def sample():
    return split(*build())
