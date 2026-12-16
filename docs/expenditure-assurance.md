# Expenditure reconciliation

Arthrun checks economic evidence alongside LiteLLM and Langfuse. It does not
replace their routing, observability, or provider billing systems.

`arthrun reconcile --gateway gateway.jsonl --observations observations.jsonl
--contract contract.json` checks a deliberately narrow native JSONL subset:
LiteLLM standard-logging records and Langfuse observations_v2 generation records.
It validates one expected physical attempt against both views and counts its
provider charge once. The contract must independently enumerate all attempts,
provider/account/request identities, model aliases, price revisions, project,
trace and usage-key mapping. Extra, missing, duplicate or conflicting records
block a complete total. Explicit zero is different from absent cost.

Supported usage is inclusive flat-rate text input/output with disjoint cache read
and cache write buckets. No tiering, response-cache hits, audio, tools, reasoning
fees, credits, taxes or arbitrary export fields are inferred. A callback for one
logical request does not establish retry completeness. Retain each physical send.

`arthrun quality bundle.json sidecar.json` adds independently supplied charge
lines, price cards, USD invoice allocations, historical observation/score digests
and planned trial identities to an existing imported evidence bundle. It detects
duplicate physical charge candidates, missing allocations, changed historical
evidence and price inconsistencies. Caller assertions and invoice documents are
not authenticated. A missing inventory entry cannot be discovered if every
capture and source omits it. Neither a successful join nor arithmetic agreement
promotes an estimate into verified invoice expenditure.

Use `arthrun assess` for different but internally consistent logged point-price
estimates plus independently justified tariff intervals. That mode returns
`provider_total_usd: null` even when both point estimates agree.

The reproducible invented files are in `examples/assurance`. Existing offline
`arthrun-import-langfuse` and `token_guard.langfuse` APIs remain supported. See
[Langfuse import](langfuse.md) and [LiteLLM callback contract](litellm.md) for their
separate input contracts; arbitrary native exports are not interchangeable.
