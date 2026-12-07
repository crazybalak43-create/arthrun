# LiteLLM integration contract

The adapter is optional, pinned to LiteLLM 1.80.0, and rejects other installed versions. Version 1.80.0 is an SDK contract baseline, not a current production security recommendation. Do not replace a production gateway version to run this preview. Port and retest the adapter for the deployment's approved release first.

References checked on 2026-12-06:

- [LiteLLM custom callback documentation](https://docs.litellm.ai/docs/observability/custom_callback)
- [Pinned release metadata](https://pypi.org/pypi/litellm/1.80.0/json)

Installed `litellm/integrations/custom_logger.py` was inspected. The four supported methods are `log_success_event`, `log_failure_event`, `async_log_success_event`, and `async_log_failure_event`, each taking `(self, kwargs, response_obj, start_time, end_time)`. Tests use the actual CustomLogger and ModelResponse classes, both sync/async hooks, and an SDK mock-completion dispatch into the registered logger. No paid provider call is made. The current docs also discuss newer deployment hooks; this release does not claim compatibility with them.

Register `logger = make_logger(ledger, prices)` from `token_guard.litellm_adapter`, then `litellm.callbacks = [logger]`. Pass `metadata={'token_guard': metadata}` on each explicit attempt. The required metadata keys are:

```python
metadata = {
    'event_id': 'unique-attempt-id',
    'manifest_sha256': fingerprint(manifest),
    'workflow': manifest['workflow'],
    'policy': 'baseline',
    'task': 'task-1',
    'attempt': 0,
    'model': 'provider-model-with-explicit-price',
    'price_revision': 'verified-rate-revision',
    'verifier': manifest['verifier'],
    'overhead': {'verification': None, 'human': None, 'tools': None, 'infrastructure': None},
    'explicit_attempts': True,
}
```

Use a ledger per evaluation run. Turn off SDK retries (`num_retries=0`) and avoid Router fallbacks. Implement and record each retry in the calling application; reserve the entire retry bound before dispatch. Metadata model identity must equal `kwargs['model']`; resolve provider/deployment aliases to a verified price revision outside this adapter. The adapter deliberately ignores LiteLLM's `response_cost`, since a computed callback value is not invoice evidence.

Usage comes from standard prompt/completion counts. Cached input is preserved when explicitly supplied; absent cache counts remain `None`. Malformed counts, inconsistent totals, audio usage, cache creation or ambiguous cache-read semantics produce unknown usage/cost. Missing price likewise produces unknown cost. These events remain available for audit but fail economic comparison. Streaming is rejected.

Callbacks record `verification='incomplete'` and `terminal=False`. After the independent task verifier finishes, call `ledger.finalize(event_id, outcome, verifier_revision)` for the last attempt. Supply known overhead in the callback metadata, or leave **all four** categories `None` and later call `ledger.allocate_overhead(event_id, complete_overhead)` on each attempt. That immutable attachment preserves the original observation and records the later allocation separately. Partial and repeated allocations are rejected. The economic engine compares `ledger.evaluation_events()` and requires all overhead to be known.

The callback stores only allowlisted opaque IDs, usage, accounting and verifier fields. Messages, response content, API keys, headers and exception text are not persisted. Metadata must not contain sensitive information in the allowlisted identifiers. LiteLLM may log its own payloads independently; configure those systems separately.
