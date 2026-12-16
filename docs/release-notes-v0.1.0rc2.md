# v0.1.0rc2 — selective economic assurance engineering preview

This source preview adds persistent local budget reservations, independent
expenditure and quality diagnostics, strict native reconciliation, conservative
cost/tariff intervals and experimental durable physical-attempt capture. It
preserves legacy imports/commands, existing research evidence and the public core
schema. It does not authorize production optimization or establish customer savings.

## Qualification scope

The previous public commit is `498fd367cc40192a810558d6fd284a93e0f08432`.
Its 152 repository tests, eight separate research-integrity tests and clean install
were independently qualified before integration. The redelivered cumulative input
was 4,365,440 bytes, SHA-256
`dfeba6451dc2869a92544a2a904e53af3a9dd78af380f1e4606c88d526ac6ea3`;
all 159 internal checksums and all 347 source tests were independently verified.
The cumulative research preview is not redistributed by this release.

The integrated suite contains 391 methods: 152 existing public methods, 228
inherited/adapted engineering methods, and 11 new integration/regression methods.
Concurrency, process hard-exit, restart, duplicate charge/attempt, incomplete
evidence, critical quality, leakage and exact interval-oracle tests are included.
The full optional LiteLLM run has zero skips; core-only runs skip its 12 optional
contract methods. Separate offline research verification retains eight integrity
tests. Tests describe software behavior, not evidence authenticity or production
financial guarantees. See CI for the exact revision and executed environment.

The wheel was built and installed in a clean environment; legacy and unified
commands were exercised outside the checkout, including capture begin/finish/seal,
conditional assessment and a wrong external seal. A package dependency allowlist,
artifact inventory inspection and a heuristic privacy/claim scan supplement manual
review. Original public research bytes and copyright notices are preserved.

## Measured local evaluator runtime

Median of three runs on invented matched workloads, Python 3.12.14, Windows:

| Tasks | Attempts | Previous seconds | New seconds | Ratio |
|---:|---:|---:|---:|---:|
| 50 | 100 | 0.019056 | 0.013779 | 1.38× |
| 250 | 500 | 0.200057 | 0.072312 | 2.77× |
| 1,000 | 2,000 | 1.957850 | 0.290268 | 6.74× |

The change snapshots and hashes the manifest once per comparison. Report parity
and nine clean/error variants matched the pinned public evaluator. Caller mutation
during iteration is deliberately isolated by the snapshot. These local algorithm
timings exclude ingestion, network, capture and production workloads and establish
no product-wide tenfold performance claim. Reproduce with
`python tools/benchmark_evaluator.py` from a Git checkout containing the baseline.

## Pinned pricing-component comparison

| Component | Commit | Git blob |
|---|---|---|
| LiteLLM `litellm/cost/shared/custom_pricing.py` | `00dcb768356a6d8c8fdfb840bd59c10a812be530` | `830ac2ec3c714e0ee0eb8c9122485e42a1544e69` |
| Langfuse `packages/shared/src/server/pricing-tiers/calculateModelUsageCosts.ts` | `c633a99bafdea6bc6936357057ebec6f5fa4bada` | `1569b31d3d74f14b2a1f7c1a2adc22371e4925b8` |

Sources were independently fetched and Git-blob verified. Both executed components
matched all 200 invented known-price controls within 10^-12 USD. LiteLLM's helper
executes verbatim with a type-annotation name shim. Langfuse's inferred-cost function
and four constants are extracted by TypeScript AST and run with a minimal
`price.mul().toNumber()` adapter. This excludes catalog/tier matching, full
Decimal.js, server ingestion, database and product behavior.

One deliberately constructed, equal-recorded-quality example omits uncertain cache
prices from the point components. Baseline point cost is 0.12 USD; candidate point
costs are 0.11 USD (LiteLLM fallback) and 0.03 USD (Langfuse omitted unpriced bucket).
Arthrun receives additional externally justified cache-write bounds and reports a
candidate interval of 0.15–0.19 USD and `conditional_fail`. A conventional 1% rule
on point values would approve; that rule is not a native competitor recommendation.
When both components receive the same bounds through conventional endpoint
wrappers, both match the interval verdict. This illustrates information and
accounting scope, not a defect frequency, proprietary mathematical advantage,
overall superiority or realized savings.

Reproduce with Node, TypeScript 5.9.3 and
`python tools/compare_pricing.py --typescript /path/to/typescript`. The script
fetches pinned source into temporary storage and checks hashes before executing;
competitor source is not bundled in this release. Native pricing is separate from
the older installed SDK compatibility baseline below.

## Actual local component probe and limitations

LiteLLM SDK 1.80.0 made three real HTTP sends to a loopback mock provider, including
one failed physical attempt and one explicit retry with automatic retries disabled.
Each send's registration was checked by the receiving server. Langfuse SDK 5.3.0
exported three OTLP spans carrying the exact attempt metadata to a local mock
collector. Both persistent ledgers completed with no unresolved attempts in this
controlled run. Reproduce with `pip install -c constraints-litellm.txt '.[qualification]'`
and `python tools/qualify_components.py`.

This tests SDK components and instrumentation order, not a deployed gateway,
Langfuse server/export or authenticated production billing. A local deployment
attempt found Docker's Linux engine unavailable. No hidden retry interception,
atomic cross-ledger transaction or exactly-once remote execution is claimed.
Capture overhead is unmeasured economically and must be included in any prospective
fully loaded evaluation. Model API expenditure for qualification was **$0**.

## Changes from the preview and retained boundaries

Capture's evidence correlation was separated from private optimization imports.
Public capture performs reconciliation/basic assessment only. Advanced optimization,
learning, research state, experiment records and protected gates remain private.
Strict bounded JSON loading now rejects duplicate keys/nonfinite numbers across
the new evidence commands and avoids echoing raw records or arbitrary input paths.
The first Windows build exposed a README encoding error; UTF-8 corrected it.
The component harness initially retained a SQLite handle during cleanup; explicit
closure corrected the harness. No such harness failure is counted as a passing run.

Baseline Floor + Economic Alpha, the five control layers (Model, Execution,
Infrastructure, Workflow/Context, Behavioral), falsification-first evaluation,
equal-information comparators, complete expenditure accounting, baseline-only
production dispatch and historical research branches remain unchanged. No protected
holdout, unauthorized live experiment or paid model call was run. Independent 1%
net realized savings remains unestablished; 15% remains a separate ambition.
