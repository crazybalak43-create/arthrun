"""Conservative single-experiment reservation ledger; no provider client included.

All arms, retries, acquisition and verification share one ledger. Reservations
are never refunded, including on transport errors. Use a fresh ledger only for
a genuinely distinct preregistered experiment. Prices must be verified before use.
"""
from decimal import Decimal
import json


class BudgetGuard:
    def __init__(self, log_path):
        self.cap = Decimal('0.10')
        self.reserved = Decimal(0)
        self.pending = {}
        self.halted = False
        # Exclusive creation prevents an accidental ledger reset on restart.
        self.log = open(log_path, 'x', encoding='utf-8')
        self._event('init', cap_usd=str(self.cap))

    def _event(self, event, **data):
        self.log.write(json.dumps(dict(event=event, **data)) + '\n')
        self.log.flush()

    def reserve(self, call_id, input_ceiling, output_ceiling,
                input_usd_per_million, output_usd_per_million):
        if self.halted or call_id in self.pending:
            raise RuntimeError('Halted or duplicate call')
        if any(type(x) is not int or x < 0 for x in (input_ceiling, output_ceiling)):
            raise ValueError('Token ceilings must be nonnegative integers')
        rates = tuple(Decimal(str(x)) for x in
                      (input_usd_per_million, output_usd_per_million))
        if any(not x.is_finite() or x <= 0 for x in rates):
            raise ValueError('Require positive finite verified prices')
        bound = (input_ceiling*rates[0] + output_ceiling*rates[1])/1000000
        if self.reserved + bound > self.cap:
            self._event('blocked', call_id=call_id, bound_usd=str(bound))
            raise RuntimeError('Experiment budget exceeded before dispatch')
        self.reserved += bound
        self.pending[call_id] = (input_ceiling, output_ceiling, rates, False)
        self._event('reserved', call_id=call_id, bound_usd=str(bound),
                    total_reserved_usd=str(self.reserved))
        return bound

    def record_usage(self, call_id, input_tokens, output_tokens, cached_tokens=0):
        i, o, rates, done = self.pending[call_id]
        valid = (not done and all(type(x) is int and x >= 0 for x in
                 (input_tokens, output_tokens, cached_tokens)) and
                 cached_tokens <= input_tokens and input_tokens <= i and output_tokens <= o)
        if not valid:
            self.halted = True
            self._event('halted', call_id=call_id, reason='Usage invalid or exceeded reservation')
            raise RuntimeError('Usage invalid or exceeded reservation')
        # Conservative ceiling, NOT billed expenditure when cache discounts apply.
        ceiling = (input_tokens*rates[0] + output_tokens*rates[1])/1000000
        self.pending[call_id] = (i, o, rates, True)
        self._event('usage', call_id=call_id, input_tokens=input_tokens,
                    output_tokens=output_tokens, cached_tokens=cached_tokens,
                    undiscounted_cost_ceiling_usd=str(ceiling))
        return ceiling
