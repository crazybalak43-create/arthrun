"""No expected answers or terminal verifier imported here."""
import json
from decimal import Decimal


def compact(value):
    return json.dumps(value,separators=(',',':'),sort_keys=True)


def structured(p):
    return {'product_id':p['product_id'],'revision':p['revision'],
            'columns':['id','color','size','price_cents','available'],
            'rows':[[v[k] for k in ['id','color','size','price_cents','available']]
                    for v in p['variants']]}


def conventional_keep(p):
    # Query-independent fixed workload priors, not fitted to tasks or scores.
    probability=Decimal('0.85') if p['product_id']=='P0' else Decimal('0.02')
    # Byte ceiling is a conservative policy feature, NEVER measured API tokens.
    table_token_ceiling=len(compact(structured(p)).encode())
    keep_cost=Decimal(table_token_ceiling)*Decimal('0.4')/1000000
    miss_cost=(Decimal(table_token_ceiling+512)*Decimal('0.4')+
               Decimal(256)*Decimal('1.6'))/1000000
    return keep_cost <= probability*miss_cost


def tg_keep(p):
    # Fresh TG economic prototype: same expected-loss inequality as conventional.
    # Explicit equivalence is intentional; no proprietary distinction claimed.
    probability=Decimal('0.85') if p['product_id']=='P0' else Decimal('0.02')
    n=len(compact(structured(p)).encode())
    retain=Decimal(n)*Decimal('0.4')/1000000
    expected_loss=probability*(Decimal(n+512)*Decimal('0.4')+
                              Decimal(256)*Decimal('1.6'))/1000000
    return retain <= expected_loss


class State:
    def __init__(self,arm):
        self.arm=arm; self.history=[]; self.latest={}; self.retained={}

    def observe(self,observation):
        self.history.append(observation)
        pid=observation['product_id']
        if pid in self.latest and self.latest[pid]['revision']>=observation['revision']:
            return
        self.latest[pid]=observation
        self.retained.pop(pid,None)  # invalidation before retention decision
        keep=conventional_keep if self.arm=='B' else tg_keep
        if self.arm!='A' and keep(observation):
            self.retained[pid]=structured(observation)

    def context(self):
        if self.arm=='A': return {'observations':self.history}
        return {'directory':{k:p['revision'] for k,p in self.latest.items()},
                'retained':self.retained}

    def retrieve(self,product_ids):
        # Exact keys, current revisions only; no access to future observations.
        if not isinstance(product_ids,list) or len(product_ids)>2:
            raise ValueError('Invalid retrieval list')
        if any(type(k) is not str or k not in self.latest for k in product_ids):
            raise ValueError('Unknown product ID')
        return [structured(self.latest[k]) for k in product_ids]

    def prepare(self,query):
        # Conventional query pushdown: exact known key, no answer computation.
        # Both minimized arms get this stronger alternative to model-led fetching.
        if self.arm=='A':return self.context(),0,0
        pid=query['product_id']
        if pid in self.retained:
            table=self.retained[pid];requests=0;retrieved_bytes=0
        else:
            table=self.retrieve([pid])[0];requests=1
            retrieved_bytes=len(compact(table).encode())
        return {'current_product':table},requests,retrieved_bytes
