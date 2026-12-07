"""Fail-closed, single-process reservation manager. No network enforcement."""
from decimal import Decimal
from threading import RLock
from .core import Invalid, Price, money, count, identity, decimal_context


class BudgetGuard:
    def __init__(self, limit="0.10"):
        self.limit = money(limit)
        self.spent = Decimal(0)
        self.pending = {}
        self.used = set()
        self.lock = RLock()
        self.blocked = False

    @decimal_context
    def reserve(self, experiment, price, max_input, max_output, max_attempts,
                overhead_upper, credentials_verified=False, prices_verified=False):
        """All attempts reserved up front at the more expensive cached/uncached rate.

        Bounds must cover provider tokenization, hidden output and every fee. Caller
        must enforce caps and disable unbounded SDK retries before dispatch.
        """
        identity(experiment)
        if credentials_verified is not True or prices_verified is not True or not isinstance(price, Price):
            raise Invalid("verified credentials and prices required")
        for v in (max_input, max_output, max_attempts):
            count(v)
        if not max_attempts:
            raise Invalid("attempt bound required")
        upper = ((max_input * max(money(price.input_per_million), money(price.cached_per_million))
                  + max_output * money(price.output_per_million)) / Decimal(1_000_000)
                 + money(overhead_upper)) * max_attempts
        with self.lock:
            if self.blocked or experiment in self.used:
                raise Invalid("guard blocked or experiment id reused")
            if self.spent + sum(self.pending.values(), Decimal(0)) + upper > self.limit:
                raise Invalid("budget exceeded")
            self.pending[experiment] = upper
            self.used.add(experiment)
        return upper

    @decimal_context
    def settle(self, experiment, actual):
        with self.lock:
            if experiment not in self.pending:
                raise Invalid("unknown reservation")
            if actual is None:
                self.blocked = True  # preserve full reservation; no automatic release
                raise Invalid("unknown settlement; all further dispatch blocked")
            try:
                actual = money(actual)
            except Invalid:
                self.blocked = True
                raise
            if actual > self.pending[experiment]:
                self.blocked = True
                raise Invalid("bound breached; reservation retained and dispatch blocked")
            self.spent += actual
            del self.pending[experiment]
