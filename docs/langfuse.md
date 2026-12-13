# Offline Langfuse import

This engineering preview imports a bounded subset of enriched Langfuse exports
into Arthrun's existing matched evaluator and evidence-readiness checker. It makes
no network calls and adds no runtime dependency. No genuine customer export or
live Langfuse deployment has been tested.

## Run the invented example

Install from this source checkout with `python -m pip install .`, then:

```sh
arthrun-import-langfuse --observations examples/langfuse/observations.jsonl --scores examples/langfuse/scores.jsonl --mapping examples/langfuse/mapping.json --out new-bundle.json
token-guard --readiness new-bundle.json
```

`python -m token_guard.langfuse` exposes the same importer. It writes exclusively
to a new path and prints readiness blockers in its JSON report. Exit 0 means the
bundle was written, even when readiness is `missing_evidence`; exit 2 means import
failed. The standalone readiness command exits 2 when evidence is missing.
Redirect importer stdout to retain its receipts and readiness report.

The fixture has five attempts for two tasks: baseline USD 0.100 / two successes =
USD 0.050 per success; candidate USD 0.060 / one success = USD 0.060, including a
retry. All values and outcomes are invented. Readiness blocks equal-quality
interpretation of the cheaper candidate. No inference is performed.

## Locally mirrored completed exports

Obtain authorized exports yourself. Mirror full object keys beneath a local root:

```sh
arthrun-import-langfuse --export-root local-mirror --export-manifest run-1.json --export-manifest run-2.json --mapping mapping.json --out bundle.json
```

The loader follows `files[].key`, checks uploaded sizes before decompression and
physical record counts before deduplication, and checks project identity. It
accepts manifest version 1, `fileType: JSONL`, `format: jsonl-raw` or `jsonl-gzip`,
boolean `compressed`, and integer `sizeBytes`/`rowCount`. Both `observations_v2` and
`scores` must be declared, including empty score files. Dual-layout legacy
`traces`/`observations` entries are ignored; other formats/tables fail closed.
Additive fields are ignored. Object paths cannot escape the local mirror.

Reports contain consumed file/manifest SHA-256 hashes. Checks detect local
truncation or corruption; they do not authenticate manifests or population
completeness. No window-boundary semantics are inferred. Identical records across
windows are deduplicated by project and ID; conflicting versions are rejected.
Repeated `--observations`/`--scores` paths also accept `.jsonl.gz`, but bypass
manifest checks and produce no manifest receipts. Unmapped traces in the selected
project are counted in report notes. Externally omitted retries cannot be detected.

## Mapping and supported semantics

Copy `examples/langfuse/mapping.json` and replace all invented values. Supply the
matched task manifest, policy revisions, every attempt trace and attempt number,
runtime hashes, matching comparison-label revisions, terminal score IDs, external
grouping/quality references, and four non-overlapping overhead categories. The
all-attempt completeness assertion must explicitly be true. Mapping is manual;
no experimental arms, runtime identities or external attestations are discovered.

- A distinct trace is one attempt. One or more finished sibling GENERATION rows
  are summed in exact decimal arithmetic, with overhead once per attempt. Mixed
  models use `langfuse-multi-model`; token/cache usage stays unknown. Aggregated
  events use trace IDs; report notes retain contributing observation IDs.
- Optional SPAN/EVENT containers cannot carry nonzero cost. Missing parents,
  cycles, nested generations, embeddings and other agent/tool observation types
  are rejected. Parent trace totals are never added to generation costs. Separate
  tool expense needs justified overhead without overlapping provider allocations.
- A selected terminal score must be the exact trace-level BOOLEAN 0/1 score ID
  and name, from API, ANNOTATION or EVAL. Observation/session/dataset-level scores
  and numeric/categorical/text rubrics are unsupported. Scores do not certify
  independent quality.
- `total_cost` remains an estimate, never invoice settlement or reconstructed
  measured expenditure. Zero can mean unrecorded cost and remains unknown unless
  the caller attests zero provider cost for the entire attempt. Missing costs or
  overhead block comparison. If present, `cost_details.total` must agree with
  `total_cost`; categories are not added again. There is no repricing.
- Select `core`, `model` and `usage` observation field groups. Model names must
  satisfy Arthrun's existing opaque-identity character/length contract. Unneeded
  optional columns are ignored. Timestamps accept documented UTC strings. Prompts,
  outputs, metadata and score comments are not copied into bundles or errors.

The evaluator retains complete-population, retry, outcome and accounting checks.
Readiness retains comparison-label checks across policies and retries. Neither
command authenticates hashes, score independence or caller attestations. The
importer is in-memory; large exports require operational limits. CSV, JSON arrays,
Parquet, legacy traces, live APIs, downloads and automatic mapping are unsupported.

## Official schema basis

Checked 2026-12-13 against the official [blob export documentation](https://langfuse.com/docs/api-and-data-platform/features/export-to-blob-storage):
enriched fields, score nullability, field groups, manifests and zero-cost behavior.
Manifest/file-format details were checked independently in official source:
[manifest.ts](https://github.com/langfuse/langfuse/blob/main/worker/src/features/blobstorage/manifest.ts)
(Git blob `3342913d50e96598d623dd763033d394186645ba`) and
[exportTable.ts](https://github.com/langfuse/langfuse/blob/main/worker/src/features/blobstorage/exportTable.ts)
(Git blob `bdb30edd31753e71f573e9cad7558f8a79760c42`). These are file-content
identifiers, not commit IDs. Constructed schema tests do not establish real-export
or all-deployment compatibility.

## Usefulness against conventional alternatives

`python tools/qualify_langfuse.py` independently executes a SQLite aggregation on
the invented records, aggregating provider rows before joining attempts to avoid
multiplying overhead. Costs, retries, successes and cost-per-success match Arthrun
exactly. An informed SQL/Python pipeline can reproduce the arithmetic and implement
equivalent safeguards. No performance or economic advantage is claimed.

The practical contribution is a reusable package command for export validation,
conservative accounting and immediate readiness blockers without a new SDK. Manual
provenance/attempt mapping remains substantial. Setup-time improvement, real-export
defects, customer demand and willingness to pay are unmeasured. This is a scoped
developer/portfolio artifact; startup viability, premium-job outcomes and externally
verified fully loaded savings remain unproven. No paid access or inference is
needed to demonstrate it.
