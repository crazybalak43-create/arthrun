# Evaluation methodology

## Unit and comparator

The evaluation unit is one declared task, with one logical text completion and zero or more explicit retries. Each physical attempt gets its own event and ordinal starting at zero. All attempts, including failed attempts, contribute cost. General DAG workflows and branching tool loops need a richer execution graph and are outside v0.1.

Freeze a task manifest before evaluation. Include task content SHA256 values, dataset revision, workflow identity, execution revision (runtime, prompting and resource settings), verifier revision and policy configuration revisions. Policies may differ only in the predeclared intervention; describe that intervention in the manifest. The manifest fingerprint binds every event. Identical IDs alone do not establish equivalence. The engine checks binding and completeness; the operator must check that hashes and declared revisions actually describe the executed artifacts. A fingerprint does not prove execution provenance.

Use the same task population, resource accounting boundary and verifier for both policies. Run all tasks, including hard cases, and preserve failures. Use independent ledgers/manifests for replicates; v0.1 does not pool repeated task IDs. Do not use protected holdouts. No protected evaluation is implemented or authorized by this release.

## Fully loaded economics

For one attempt, provider cost plus verification, human, tools and infrastructure cost forms fully loaded cost. These USD costs must be explicitly known, even when zero. Assign fixed costs by a documented allocation rule before evaluation. Include failed verifier work, human review time at a declared rate and other workflow-specific charges in those categories. Missing categories or `null` block comparison.

For each policy:

```text
total cost = sum of fully loaded costs over every attempt on every manifest task
verified successes = number of terminal tasks that pass the declared verifier
cost per verified success = total cost / verified successes
```

Zero successes produces `null`, never zero cost per success. Incomplete verification blocks comparison rather than silently dropping tasks. A completed failure remains in the denominator population for success rate, and its cost remains in the numerator. HTTP/API success is not task success.

Input tokens include cached input tokens. Reconstruction uses `(input - cached) * uncached rate + cached * cache rate + output * output rate`, with rates per million tokens. Missing cache usage blocks reconstruction. Decimal strings avoid binary floating point; report values are USD without implied invoice rounding. The engine supports one pinned price revision per event and rejects cost/price inconsistencies. Taxes, credits, minimum charges and provider-specific billing need explicit external allocation. This is not a general invoice calculator.

Compare success rate and cost per success together. A lower total cost can reflect more failures. The report is descriptive, not a causal estimate, significance test or noninferiority decision. A credible quality claim needs predeclared thresholds, enough independent tasks and uncertainty analysis appropriate to the sampling design. The three-task fixture supports none of those claims.

## Evidence taxonomy

| Label | Meaning and required boundary |
|---|---|
| `measured_usage` | Token usage reported by the instrumented response; does not prove billing or task success. |
| `reconstructed_expenditure` | Usage priced from a named rate revision; checked against that rate during comparison. Not invoice settlement. |
| `modeled_replay` | Simulated policy/usage economics. All bundled examples use this class and `synthetic=true`. |
| `estimate` | Explicit estimate or unavailable observation. A finite stated estimate may be compared only with the same evidence class; unknown values still block. |
| `verified_invoice_settlement` | Separate caller-attested invoice allocation reconciled exactly to one real request's reconstructed provider cost; reviewer and invoice reference required. |

Usage and expenditure are separate axes. The comparison refuses heterogeneous evidence pairs or synthetic/real mixtures. Invoice settlement never changes a reconstruction label, and never authenticates an invoice automatically. Keep sensitive invoice documents outside the public repository. External attestation remains the reviewer's responsibility; the library only checks arithmetic and records the reference.

## Shadow evaluation

Shadow mode checks observed fully loaded cost against a threshold and records an opportunity for a future alternative-policy experiment. Unknown accounting produces an accounting-review opportunity. It does not change routing, retries, models, budgets or production decisions, and no shadow record contains a counterfactual savings value. Such a value requires an observed, matched alternative evaluation under a predeclared protocol.
