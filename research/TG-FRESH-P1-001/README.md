# Frozen live stateful-minimization pilot

**This experiment demonstrated no incremental API-cost advantage for Token Guard
over the conventional minimization comparator. It does not establish statistical
quality equivalence.** It is a reproducible research record, not a production savings
claim, proprietary-moat validation, or independent reproduction of historical TG.

## Reproduce the analysis without API access

Python 3.10+; standard library only. From this directory:

```sh
python audit.py
python -m unittest discover -s . -p test_audit.py -v
```

Neither command calls a provider, reads an API key, or incurs API expenditure.
The tests block socket connections. Do not execute `frozen/run.py`: that is the
original paid-run source, archived solely to preserve the executed implementation.
Do not rerun or tune this scored experiment. The offline audit recomputes costs,
checks frozen hashes and all request/response/ledger pairings, independently checks
terminal answers, and writes machine-readable/CSV results.

## Verified result

| Arm | Input / output tokens | Cached | Calls | Retrieval requests | Extra turns | API USD | Correct checkpoints |
|---|---:|---:|---:|---:|---:|---:|---:|
| A: raw observations | 3,428 / 203 | 0 | 8 | 0 | 0 | 0.0016960 | 8/8 |
| B: conventional minimization | 2,353 / 210 | 0 | 9 | 3 | 1 | 0.0012772 | 8/8 |
| C: TG economic prototype | 2,353 / 210 | 0 | 9 | 3 | 1 | 0.0012772 | 8/8 |

Total: **$0.0042504**, reconstructed from 26 real provider usage responses and
the applicable official rates. Reserved maximum: **$0.098304**, below $0.10. This
is usage-derived expenditure, not verified invoice settlement. Both B and C saved
**24.693396%** API cost relative to raw observations; C saved **0%** relative to B.
Each minimized arm had two local prefetches and one model-requested retrieval.
The deletion trajectory cost *more* than raw observations because of that extra
model turn. See results/paired_task_results.csv for all paired task outcomes.

Price calculation per call, in USD:

```text
((input_tokens - cached_tokens) * 0.40
 + cached_tokens * 0.10
 + output_tokens * 1.60) / 1,000,000

sum(A, B, C) = 0.0016960 + 0.0012772 + 0.0012772 = 0.0042504
(A - B) / A * 100 = 24.693396226415...%
(B - C) / B * 100 = 0%
```

## Why B and C matched

This was **implementation/policy equivalence**, not a distinct TG policy that
merely encountered no incremental opportunity. See ANALYSIS.md for the algebra,
shared code paths, exact trace comparisons and the query-pushdown limitation.
Equivalent inputs do not guarantee identical stochastic model outputs; the matching
retrieval decisions, output lengths and usage were additionally observed in these
recorded responses. They are not assumed from code equivalence alone.

**Classification: insufficiently informative test for TG-specific advantage.**
The frozen implementation executed successfully and all sampled answers were
correct. But B/C were equivalent by design, and query-aware projection also made
the model context independent of whether the requested table was retained or
prefetched. This test cannot distinguish a TG mechanism from conventional expected
value or isolate retention's API-cost effect. It is not evidence that all economic
retention mechanisms fail. This limits the study design rather than demonstrating
a runtime implementation failure or scoped failure of a distinct TG mechanism.

## Scope and integrity

Four synthetic task trajectories, each with two checkpoints: availability, price,
deletion and out-of-order revision. The effective paired task count is four;
checkpoints within a trajectory are dependent. Observing zero errors/regressions
does not establish statistical equivalence, noninferiority or production quality.
No fully loaded 1% incremental advantage or 15% differentiation is established.
The CPU price is assumed, controller timings are noisy, and several economic cost
categories remain unpriced. All three State objects also preserve full backend
history: this is context minimization, not proven storage-memory reduction.

No historical archives or protected holdouts are included. Gates 1 and 2 remain
closed, no protected look was added, and the protected look counter remains 8.
No extra paid API calls were made while auditing or packaging this asset.

## Contents

- frozen/: byte-preserved protocol, all executed source, task manifest, independent
  original verifier and pre-inference freeze hashes.
- records/: provider request/response records with usage unchanged, BudgetGuard
  log, predictions/overhead, status, price facts and redaction provenance.
- audit.py: new independent offline accounting/terminal audit.
- test_audit.py: audit integrity and tamper-rejection tests.
- results/: independently recomputed totals, paired task CSV and checkpoint results.
- PROVENANCE.md and LICENSE: publication boundary and licensing.

Next decision: retain the useful conventional minimization mechanism; specify an
actually distinct TG rule and a discriminating preregistered comparison before
testing TG-specific advantage. Repairing the deletion-triggered extra-turn behavior
requires a new protocol, not changes to this frozen asset.
