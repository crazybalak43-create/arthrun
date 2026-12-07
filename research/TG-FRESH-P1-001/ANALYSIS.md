# Implementation equivalence and study classification

Both retention functions in frozen/controller.py evaluate the same inequality:

```text
0.40 * n <= p * (0.40 * (n + 512) + 1.60 * 256)
```

The common divisor 1,000,000 cancels. `n` is the same serialized structured-table
UTF-8 byte ceiling, not measured API tokens. `p` is .85 for P0 and .02 otherwise.
`conventional_keep` names the left side `keep_cost` and the right side
`probability * miss_cost`. `tg_keep` calls them `retain` and `expected_loss`.
Renaming those quantities creates no policy distinction. The implementation
explicitly documented equivalence before dispatch; it was not discovered by tuning
the scored results. The fresh TG prototype does not claim historical TG fidelity.

Both arms use the same State class. They share latest-revision acceptance,
invalidation, reversible table representation, exact current-state retrieval,
task-key projection and query-aware prefetch. They receive the same initial data,
updates, queries, model snapshot, instructions and tool interface. Neither arm
computes the final variant answer in controller code. The independent verifier
operates after inference, not as a consumer or source of model context.

The offline audit walks every task's eligible updates through both executed
controllers and checks state/prepared-context equality. More importantly, it
compares the *full recorded API request sequences* for B and C at every checkpoint,
including the deletion-case retrieval follow-up. All nine B request objects match
the corresponding nine C request objects. All nine provider usage objects match.
The observed model decisions also requested the same one retrieval follow-up.
Matching model outputs are observed facts, not guaranteed by temperature=0 or
equivalent policies. Repeat live inference need not be byte-reproducible.

There is an additional design constraint: prepare(query) always sends only the
current requested product table. If it is retained, that table is used; otherwise
exact retrieval returns the same table before inference. Even a different retention
decision would not change the model input through that path, only local retrieval
work. This pilot therefore measures a combined effect of conventional representation,
revision handling and query projection versus raw history. It does not causally
isolate the contribution of the economic retention rule. The backing store is
unbounded in this pilot and all arms keep full local history.

## Classification

Primary classification: **insufficiently informative test for incremental TG
advantage**. It is a successful execution of the frozen spec but a nondiscriminating
design for comparing a TG-specific mechanism with conventional alternatives.

- **Not a runtime implementation failure:** frozen hashes match, all 26 dispatches
  reconcile with real responses and reservations, and all 24 arm-checkpoint answers
  pass the independent check. The declared prototype behaved as specified.
- **Not a scoped failure of a distinct TG mechanism:** no distinct TG decision
  rule was implemented. It would be unsupported to conclude that an untested TG
  mechanism or the broad retention/retrieval class has failed.
- **Observed scoped null result:** this declared TG prototype supplies no incremental
  API advantage over its matched conventional implementation on these four tasks.
  Their aggregate costs match at $0.0012772 each; the measured difference is zero.

The tiny difference previously reported in API-plus-assumed-CPU cost comes from
sub-millisecond runtime timing variation multiplied by an assumed CPU-hour price.
It is not a TG-specific gain and is not used as the public competitive result.
No invoice settlement or fully loaded economic validation is claimed.

## Quality limits

Eight correct checkpoints per arm and zero observed paired regressions are
descriptive sample results. There are only four constructed trajectories, not
eight independent tasks per arm or 24 independent quality observations. No
statistical equivalence/noninferiority design, power calculation, production
sampling process or approved nonzero quality margin was established. The result
does not establish statistical quality equivalence or protect against rare errors.
The null cost difference also cannot validate a >=1% incremental population benefit.
