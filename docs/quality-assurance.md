# Quality and evaluation assurance

`arthrun quality bundle.json sidecar.json` evaluates supplied evidence and returns
individual checks as `check_passed`, `blocked` or `unknown`. It never authorizes a
deployment. The sidecar must enumerate planned logical-task/trial identities
independently of observed rows. Missing trials, input drift, retry gaps and missing
terminal outcomes prevent completeness. Repeated trials remain grouped by logical
task; they do not create independent source groups.

Critical rubric checks require complete task/policy/rubric coverage, matching
rubric revisions and terminal event identities. Candidate critical failures block
even when aggregate scores look favorable. Latency checks require caller-attested
end-to-end timing, complete matched records, an SLO and a maximum paired regression.
Development leakage checks compare declared source groups and exact input digests;
they do not detect semantic overlap or prove development inventory completeness.

`token_guard.score_assurance` compares categorical label multisets structurally
and preserves small numeric differences with Decimal arithmetic. Missing criteria
produce `unknown`. Supply decimal strings for precise numeric scores; already
rounded binary floats cannot recover lost digits. Numeric summaries describe
supplied pairs, not statistical equivalence or verifier correctness.

Run the invented example:

```sh
arthrun quality examples/assurance/quality-bundle.json examples/assurance/quality-sidecar.json
```

Inspect each check and its scope. Successful accounting checks do not substitute
for independent, prospectively defined quality evaluation. No protected holdout
or frozen research gate is executed by this command.
