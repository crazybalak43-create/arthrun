# TG-FRESH-P1-001: fresh Priority 1 pilot

Frozen source/data hashes are recorded in freeze.json before any provider inference.
The protocol is a pilot, not a validation design capable of establishing a 1%
population advantage. Gates 1 and 2 remain closed. Protected look counter stays 8.
No protected or historical data is loaded. No scored outcomes may change this run.

## Dataset, task and state schedule

Four new synthetic catalog trajectories (tasks.json), two decision checkpoints each:
availability change; price change; deletion of all matching variants; and stale
out-of-order revision arrival. Each starts with two product snapshots containing
three variants. Each has an initial query, then predetermined complete snapshot
updates and a second query. IDs, observations, query order and demand priors are
constructed, not production chronology. Updates are delivered only at their
specified checkpoint. Choose cheapest available variant of specified product and
color, price tie broken by ascending variant ID. Report revision and cents; if no
match, report null variant and cents. All eight checkpoints must be exactly correct
in each arm. Every C incorrect/B correct checkpoint is a regression. No quality
margin or statistical noninferiority margin is introduced.

The consumer is an actual provider LLM, never a deterministic answer-producing
controller. verify.py is a separate terminal verifier, executed after inference,
which scans observations independently of controller state and never feeds results
back to a consumer. The live runner does not import it or expose expected answers.
Offline harness checks are not model performance measurements.

## Three matched-information arms

A: append-only original JSON observations, including superseded snapshots. Same
exact retrieval interface as the other arms; all current and past eligible evidence
already appears in context. Current revision is the maximum seen revision.

B: strong conventional structured minimization: lossless named-column row arrays,
latest-revision backing store, exact product retrieval, revision invalidation and
an ordinary expected-value retention rule. Retain table when its estimated next
prompt cost <= prior request probability * estimated miss cost. Input cost feature
is the conservative UTF-8 byte-based token ceiling, not a token usage measurement.
Miss cost includes table plus 512 input tokens and up to 256 output tokens for an
extra inference turn. Fixed priors: P0=.85, P1=.02. Rates .4 input/1.6 output per
million. These are constructed workload assumptions, never fit to scored outcomes.

C: fresh TG economic retention/retrieval prototype using the same keep-versus-miss
expected-loss inequality and same priors. Historical TG fidelity is not claimed.
The B/C formulas are deliberately algebraically equivalent: conventional expected
value fully captures this specified TG policy. No proprietary advantage can be
inferred from different labels. Any measured cost/quality difference is descriptive
model or runtime variability, not evidence of TG-specific differentiation.

Each arm gets its own identical initial backend; only observed snapshots enter it.
At each accepted newer revision, invalidate any retained table and reevaluate the
fixed rule before revealing that checkpoint's query. Equal/older revisions never
replace current tables. No controller sees the future query when retaining. Exact
retrieval reads only the latest eligible table, never future events. Retrieved
evidence lasts for the current decision; it does not override retention policy.
All evidence is obtained from free synthetic local tools; model use of it is paid.
No hidden outcomes or scored feedback enter retention. No self-learning claim.

The same system instructions, model, output cap and retrieval action syntax apply
to all arms. Arm names are not sent to the model. Consumers can return a final JSON
answer or request up to two exact product IDs in one retrieval. Retrieval causes
one further inference; no additional retrieval round is permitted. Malformed or
truncated answers fail quality; no repair calls. Total max two calls per checkpoint.
Run task order fixed; rotate arm execution order by task plus checkpoint index.

## API, hard budget and economics

Provider: OpenAI standard Chat Completions, no built-in paid tools; model snapshot
gpt-4.1-mini-2025-04-14. Official source: model pricing Markdown URL in config.json.
Verified here: $0.40 uncached input, $0.10 cached input, $1.60 output per million.
The official catalog marks this model deprecated. An authenticated model GET must
succeed locally before dispatch. No fallback or silent snapshot change is allowed.
Any unavailability blocks this frozen experiment rather than starting a new test.
Prices are re-fetched and parsed before live execution; mismatch blocks dispatch.

4 tasks * 2 checkpoints * 3 arms * max 2 calls = 48 calls. Each reserves 4096 input
and 256 output tokens at full uncached rates: $0.002048 per call. Combined ceiling
is $0.098304 < $0.10. This includes all possible retrieval inference. Zero retries,
zero paid verification, zero model-based preprocessing or price/authentication
inference. Local independent terminal verification incurs no API cost.

The fixed text-only byte-BPE input is bounded at 3072 UTF-8 content bytes plus a
conservative 1024-token allowance for at most four plain chat messages and JSON
response-mode framing. This byte count is used ONLY as a worst-case input ceiling,
never substituted for measured tokens. Every actual request is checked, including
retrieval responses; oversize requests abort before dispatch. Output is explicitly
capped server-side. Usage exceeding a reservation halts the experiment. This framing
allowance is conservative engineering reasoning, not a provider-supplied tokenizer
guarantee or an account-level billing cap.

All 48 maximum call slots are reserved in one BudgetGuard ledger before the first
request. No reservation is refunded, including failed or uncertain requests. The
non-resumable live_run directory is created exclusively. Never delete it to rerun
or create another output directory for the same experiment. On transport errors,
missing usage, model/tier mismatch or accounting failure stop, retain artifacts,
and reconcile; do not retry. Authorization comes only from OPENAI_API_KEY, never
Codex session tokens. Credentials are neither written to files nor printed.

Record every request and response (no authorization headers), actual input/output/
cached tokens from provider usage, cache-adjusted USD at the checked rates,
retrieval count and response bytes, extra inference turns, controller CPU and wall
time, terminal correctness, regressions and paired task outcomes. Unanswered
dispatches remain unreconciled rather than assumed free. No provider invoice
claim. Controller timings include initial state construction, revision processing,
context packing and retrieval, not API network waiting. API serialization, report
generation, network/storage/labor and business loss are not fully priced.

CPU economic sensitivity uses an explicit assumed $0.05 per CPU-hour. Report this
separately from actual API expenditure; API plus assumed CPU is not fully loaded
economics. Report quality first. Descriptive C-vs-B cost difference is suppressed
if incomplete or any checkpoint fails exact quality. No 1% validation, 15% moat or
commercial defensibility claim is supported by four constructed trajectories.

## Decision

Complete this one pilot if credentials/model access are available. Preserve all
outcomes and failures without tuning. If B and C remain equivalent, retain the
useful conventional mechanism and require a distinctly specified TG mechanism
before any TG-specific advantage study. This does not abandon economic retention.
Historical reproduction is separate and is not a prerequisite for this pilot.

## Conventional query pushdown (included before freeze)

The task already names its product key. Both B and C therefore project context to
the requested current product and use query-aware exact prefetch when that table
was economically evicted. Retained hot tables need no lookup; cold tables cause
one local prefetch request, counted and timed as retrieval. This computes no
variant selection or expected answer. It avoids making the model pay a turn merely
to request a known key. It is available identically to B and C. Evidence retained
for other products is not sent unnecessarily. The backend remains the same for all
arms. Raw A receives the original observation history. All arms retain the same
optional model-led retrieval action; any such request incurs an additional paid
turn. Both prefetch and model retrieval are recorded separately and in totals.
This query-pushdown rule refines B/C context packaging above and is part of the
initial frozen design, not a response to model outcomes. No model has been scored.
