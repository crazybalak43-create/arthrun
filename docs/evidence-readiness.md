# Evidence readiness (engineering preview)

Arthrun complements gateways, observability and evaluation platforms. Before relying on a workflow cost claim, use `token-guard --readiness examples/readiness.json`. It exits 2 for missing prerequisites and 0 for caller-attested prerequisites. Invalid schemas fail validation. No readiness score, policy execution or savings certification is produced.

The example is entirely invented, including quality outcomes, grouping and all reference strings. It is a positive software control, not a demonstration of economic advantage or statistical quality equivalence.

The bundle contains existing `manifest`, `events` and `prices` schemas plus `evidence`. The checker calls the existing matched evaluator: it does not replace its retry, population, price, verification or overhead validation. Ledger events can be exported by an application into the existing Event schema. No automatic telemetry importer is implemented.

Evidence schema 1 is illustrated completely in the example. `comparison` is static or state_aware. Executions bind every ledger event to source/runtime input hashes and label revisions. Distinct attempts are retained; duplicate event identities are blockers. Groups map tasks to source groups; group_certification and quality_verification are external review references, not booleans certifying independence or equality. Cost_scope requires an explicit completeness attestation, allocation reference and nonoverlap reference. It must not add phase and service totals describing the same spend.

Within one comparison, all policies and attempts for a matched task must declare the same `label_revision`; a mismatch returns `comparison_labels`. Unrelated tasks may use different label revisions. The check is local to each comparison, so a separately scored comparison can use its own consistent references. Existing historical runtime-label checks remain in force. The checker does not rescore outcomes, rewrite historical references or authenticate label provenance; retain original records separately.

State-aware records must cover every compared attempt and additionally require a unique decision ID, ledger event ID, kind=pre_action, nonempty state and marginal-cost references, and timezone-aware observed_at/acted_at timestamps in order. An optional alternatives list declares observed same-state continuation and outcome references. Unsupported alternatives block readiness. No counterfactual effect is estimated. Empty alternatives does not establish causal support. Source and label bindings, timestamps, completeness and external attestations still require independent review; matching strings cannot authenticate an export.

The result lists actionable reasons and reports unique tasks separately from execution rows and declared groups. certified_independent_groups remains null: this software cannot certify independence. Terminal confidence or retry/escalation diagnostics cannot be relabeled pre-action snapshots. Aggregate cost is not marginal intervention cost. Unknown costs are never filled with zero. A prerequisite-attested result is not a statistical test, equal-quality certificate, invoice reconciliation or permission to publish savings.

## Telemetry compatibility

Exporters must preserve stable event/task identities, exact input and label revisions, every attempt, explicit cost categories and unknown values, independent verifier identities and causal timestamps. OpenTelemetry, gateway spend logs and publisher scores alone need not contain these fields. Their import, native review routing, historical state reconstruction and automatic reference authentication are NOT implemented or tested integrations. The optional existing LiteLLM adapter retains its documented limited contract.

Core usage: `from token_guard.readiness import readiness`; pass the existing validated Event objects and Price mapping with the evidence sidecar. Malformed Event/manifest data keeps existing Invalid behavior. Missing comparison prerequisites return reasons. No provider calls or private optimization algorithms are involved.
