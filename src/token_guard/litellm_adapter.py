"""Opt-in LiteLLM 1.80.0 CustomLogger, non-streaming explicit-attempt calls only.

Opaque metadata only. No messages, response content, headers or exception text.
Usage errors become unknown accounting, never fabricated zero usage/cost.
"""
from importlib.metadata import version
from .core import Event, Usage, Invalid, count

SUPPORTED_VERSION = "1.80.0"


def read_usage(response):
    if hasattr(response, "model_dump"):
        response = response.model_dump()
    if not isinstance(response, dict) or not isinstance(response.get("usage"), dict):
        raise Invalid("usage unavailable")
    u = response["usage"]
    # This adapter supports text tokens only; don't silently ignore other billing.
    if u.get("cache_creation_input_tokens", 0) not in (0, None):
        raise Invalid("cache creation billing unsupported")
    for key in ("prompt_tokens_details", "completion_tokens_details"):
        details = u.get(key) or {}
        if not isinstance(details, dict) or details.get("audio_tokens", 0) not in (0, None):
            raise Invalid("non-text usage unsupported")
    details = u.get("prompt_tokens_details") or {}
    cached = details.get("cached_tokens")
    other = u.get("cache_read_input_tokens")
    if other not in (None, 0) and cached != other:
        raise Invalid("ambiguous provider cache semantics")
    usage = Usage(u.get("prompt_tokens"), u.get("completion_tokens"), cached)
    if "total_tokens" in u:
        count(u["total_tokens"])
        if u["total_tokens"] != usage.input_tokens + usage.output_tokens:
            raise Invalid("inconsistent usage total")
    return usage


def make_logger(ledger, prices):
    if version("litellm") != SUPPORTED_VERSION:
        raise Invalid("LiteLLM version not contract-tested")
    from litellm.integrations.custom_logger import CustomLogger

    class TokenGuardLogger(CustomLogger):
        def _record(self, kwargs, response_obj):
            if kwargs.get("stream"):
                raise Invalid("streaming not supported in v0.1")
            m = kwargs.get("litellm_params", {}).get("metadata", {}).get("token_guard", {})
            required = {"event_id", "manifest_sha256", "workflow", "policy", "task", "attempt", "model",
                        "price_revision", "verifier", "overhead", "explicit_attempts"}
            from .core import exact
            exact(m, required)
            if m["explicit_attempts"] is not True:
                raise Invalid("disable SDK retries/fallbacks and instrument each attempt")
            # Provider model aliases are resolved by the caller's pinned price book.
            if kwargs.get("model") != m["model"]:
                raise Invalid("requested model differs from accounting model")
            try:
                usage = read_usage(response_obj)
            except Invalid:
                usage = None
            price = prices.get((m["model"], m["price_revision"]))
            cost = None
            if price is not None and usage is not None:
                try:
                    cost = str(price.cost(usage))
                except Invalid:
                    pass
            event = Event(event_id=m["event_id"], manifest_sha256=m["manifest_sha256"],
                          workflow=m["workflow"], policy=m["policy"], task=m["task"],
                          attempt=m["attempt"], model=m["model"], usage=usage,
                          usage_evidence="measured_usage" if usage is not None else "estimate",
                          cost_evidence="reconstructed_expenditure" if cost is not None else "estimate",
                          price_revision=m["price_revision"], provider_cost=cost, overhead=m["overhead"],
                          verification="incomplete", verifier=m["verifier"], terminal=False, synthetic=False)
            ledger.append(event)

        def log_success_event(self, kwargs, response_obj, start_time, end_time):
            self._record(kwargs, response_obj)

        def log_failure_event(self, kwargs, response_obj, start_time, end_time):
            self._record(kwargs, response_obj)

        async def async_log_success_event(self, kwargs, response_obj, start_time, end_time):
            self._record(kwargs, response_obj)

        async def async_log_failure_event(self, kwargs, response_obj, start_time, end_time):
            self._record(kwargs, response_obj)

    return TokenGuardLogger()
