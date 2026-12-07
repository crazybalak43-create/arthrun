"""Strict, USD-only accounting primitives. No provider calls."""
from dataclasses import dataclass, asdict
from decimal import Decimal, InvalidOperation, localcontext
from functools import wraps
import hashlib
import json
import re


class Invalid(ValueError):
    pass


def decimal_context(method):
    @wraps(method)
    def wrapped(*args, **kwargs):
        with localcontext() as ctx:
            ctx.prec = 64
            return method(*args, **kwargs)
    return wrapped


def money(value):
    if isinstance(value, (bool, float)):
        raise Invalid("money must be an exact decimal string or integer")
    try:
        result = Decimal(value)
    except (InvalidOperation, TypeError, ValueError):
        raise Invalid("invalid decimal") from None
    if not result.is_finite() or result < 0:
        raise Invalid("money must be finite and nonnegative")
    if result > Decimal('1000000000') or result.as_tuple().exponent < -12:
        raise Invalid("USD/rates exceed supported magnitude or 12-place precision")
    return result


def count(value):
    if type(value) is not int or value < 0 or value > 1_000_000_000:
        raise Invalid("token counts and attempts must be nonnegative integers")
    return value


def identity(value):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_.:/-]{1,128}", value):
        raise Invalid("invalid opaque identity; do not store prompts or secrets")
    return value


def exact(obj, keys):
    if not isinstance(obj, dict) or set(obj) != set(keys):
        raise Invalid("missing or unknown fields")


@dataclass(frozen=True)
class Usage:
    input_tokens: int
    output_tokens: int
    cached_tokens: int | None

    def __post_init__(self):
        count(self.input_tokens)
        count(self.output_tokens)
        if self.cached_tokens is not None:
            count(self.cached_tokens)
            if self.cached_tokens > self.input_tokens:
                raise Invalid("cached tokens exceed input tokens")


@dataclass(frozen=True)
class Price:
    model: str
    revision: str
    input_per_million: str
    output_per_million: str
    cached_per_million: str

    def __post_init__(self):
        identity(self.model)
        identity(self.revision)
        for v in (self.input_per_million, self.output_per_million, self.cached_per_million):
            money(v)

    @decimal_context
    def cost(self, usage):
        if usage.cached_tokens is None:
            raise Invalid("cache accounting unknown; cannot reconstruct expenditure")
        return ((usage.input_tokens - usage.cached_tokens) * money(self.input_per_million)
                + usage.cached_tokens * money(self.cached_per_million)
                + usage.output_tokens * money(self.output_per_million)) / Decimal(1_000_000)


OVERHEAD = {"verification", "human", "tools", "infrastructure"}
USAGE_EVIDENCE = {"measured_usage", "modeled_replay", "estimate"}
COST_EVIDENCE = {"reconstructed_expenditure", "modeled_replay", "estimate"}


@dataclass(frozen=True)
class Event:
    event_id: str
    manifest_sha256: str
    workflow: str
    policy: str
    task: str
    attempt: int
    model: str
    usage: Usage | None
    usage_evidence: str
    cost_evidence: str
    price_revision: str | None
    provider_cost: str | None
    overhead: dict
    verification: str
    verifier: str
    terminal: bool
    synthetic: bool

    def __post_init__(self):
        if not isinstance(self.manifest_sha256, str) or not re.fullmatch(r"[0-9a-f]{64}", self.manifest_sha256):
            raise Invalid("manifest SHA256 required")
        for k in ("event_id", "workflow", "policy", "task", "model", "verifier"):
            identity(getattr(self, k))
        count(self.attempt)
        if self.usage is not None and not isinstance(self.usage, Usage):
            raise Invalid("usage must be Usage or unknown")
        if (not isinstance(self.usage_evidence, str) or not isinstance(self.cost_evidence, str)
                or self.usage_evidence not in USAGE_EVIDENCE or self.cost_evidence not in COST_EVIDENCE):
            raise Invalid("invalid evidence class; settlement is separate")
        if type(self.synthetic) is not bool or type(self.terminal) is not bool:
            raise Invalid("flags must be boolean")
        if self.synthetic and (self.usage_evidence == "measured_usage" or self.cost_evidence == "reconstructed_expenditure"):
            raise Invalid("synthetic observations cannot claim measured evidence")
        if self.usage_evidence == "measured_usage" and self.usage is None:
            raise Invalid("measured usage missing")
        if self.price_revision is not None:
            identity(self.price_revision)
        if self.cost_evidence == "reconstructed_expenditure" and (self.usage is None or self.price_revision is None):
            raise Invalid("reconstruction requires usage and price provenance")
        if self.cost_evidence == "reconstructed_expenditure" and self.usage_evidence != "measured_usage":
            raise Invalid("estimated usage cannot claim reconstructed measured expenditure")
        if self.provider_cost is not None:
            money(self.provider_cost)
        exact(self.overhead, OVERHEAD)
        for v in self.overhead.values():
            if v is not None:
                money(v)
        if not isinstance(self.verification, str) or self.verification not in {"passed", "failed", "incomplete"}:
            raise Invalid("invalid verification outcome")
        if not self.terminal and self.verification != "incomplete":
            raise Invalid("only terminal attempt may carry task outcome")

    @decimal_context
    def fully_loaded(self):
        if self.provider_cost is None or any(v is None for v in self.overhead.values()):
            raise Invalid("uncertain accounting: missing cost is never zero")
        return money(self.provider_cost) + sum((money(v) for v in self.overhead.values()), Decimal(0))

    def to_dict(self):
        return asdict(self)

    @classmethod
    def from_dict(cls, obj):
        exact(obj, cls.__dataclass_fields__)
        obj = dict(obj)
        if obj["usage"] is not None:
            exact(obj["usage"], Usage.__dataclass_fields__)
            obj["usage"] = Usage(**obj["usage"])
        return cls(**obj)


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False)


def fingerprint(obj):
    return hashlib.sha256(canonical(obj).encode()).hexdigest()
