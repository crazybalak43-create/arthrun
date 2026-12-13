"""Evidence preflight around the existing matched evaluator; no savings certification."""
from datetime import datetime
from .core import Invalid, exact, identity, fingerprint
from .evaluate import compare


def readiness(manifest, events, prices, evidence):
    """Return actionable blockers. Evidence attestations require external review."""
    if not isinstance(events, (list, tuple)):
        raise Invalid("events must be a reusable sequence of Event objects")
    exact(evidence, {"schema", "comparison", "executions", "groups", "group_certification", "quality_verification", "cost_scope", "decisions", "alternatives"})
    if evidence["schema"] != 1 or type(evidence["schema"]) is not int:
        raise Invalid("unsupported readiness schema")
    if evidence["comparison"] not in {"static", "state_aware"}:
        raise Invalid("comparison must be static or state_aware")
    reasons = []
    def block(code, path, action):
        reasons.append(dict(code=code, path=path, action=action))
    report = None
    try:
        report = compare(manifest, events, prices)
    except (Invalid, TypeError, ValueError) as exc:
        block("matched_evaluation", "events", str(exc))
    if report and len({r["verified_successes"] for r in report["policies"].values()}) != 1:
        block("quality_outcomes_differ", "events", "Verified success counts differ; do not attest equal quality from lower expenditure.")
    outcomes = {}
    for event in events:
        if event.terminal:
            outcomes.setdefault(event.task, set()).add(event.verification)
    if any(len(v) != 1 for v in outcomes.values()):
        block("task_quality_mismatch", "events", "Require matched per-task verified outcomes, not merely equal aggregate success counts.")
    event_tasks = {e.event_id: e.task for e in events}
    rows = evidence["executions"]
    if not isinstance(rows, list):
        raise Invalid("executions must be a list")
    ids = set()
    observed = set()
    task_labels = {}
    for i, row in enumerate(rows):
        exact(row, {"event_id", "task", "source_sha256", "runtime_sha256", "label_revision", "runtime_label_revision"})
        identity(row["event_id"])
        if row["event_id"] in ids:
            block("duplicate_execution", f"executions/{i}", "Remove duplicate execution identities; retain distinct retry attempts.")
        ids.add(row["event_id"])
        observed.add(row["task"])
        if event_tasks.get(row["event_id"]) != row["task"]:
            block("event_task_binding", f"executions/{i}", "Bind the provenance row to the same ledger event and task.")
        expected = manifest["tasks"].get(row["task"])
        if expected is None or row["source_sha256"] != expected or row["runtime_sha256"] != expected:
            block("runtime_identity", f"executions/{i}", "Supply matching historical input hashes; contemporary source identity alone is insufficient.")
        if not row["label_revision"] or row["label_revision"] != row["runtime_label_revision"]:
            block("historical_labels", f"executions/{i}", "Bind the reference labels to the historical runtime version.")
        if row["task"] in task_labels and row["label_revision"] != task_labels[row["task"]]:
            block("comparison_labels", f"executions/{i}", "Use the same comparison-label revision for every policy and attempt of this matched task; retain historical references separately.")
        task_labels.setdefault(row["task"], row["label_revision"])
    if ids != {e.event_id for e in events} or observed != set(manifest["tasks"]):
        block("execution_coverage", "executions", "Bind every ledger attempt exactly once to the complete task population.")
    groups = evidence["groups"]
    if not isinstance(groups, dict):
        raise Invalid("groups must map task IDs to externally established group IDs")
    if set(groups) != set(manifest["tasks"]) or any(not isinstance(v, str) or not v.strip() for v in groups.values()):
        block("group_coverage", "groups", "Supply a nonempty source-group identity for every task.")
    if not isinstance(evidence["group_certification"], str) or not evidence["group_certification"].strip():
        block("independence_unknown", "group_certification", "Supply externally reviewed grouping provenance; matched tasks do not certify independence.")
    if not isinstance(evidence["quality_verification"], str) or not evidence["quality_verification"].strip():
        block("quality_unknown", "quality_verification", "Supply external matched-quality and critical-field acceptance evidence; publisher scores alone do not certify equal quality.")
    scope = evidence["cost_scope"]
    exact(scope, {"complete", "allocation_reference", "nonoverlap_reference"})
    if scope["complete"] is not True or not all(isinstance(scope[k], str) and scope[k].strip() for k in ("allocation_reference", "nonoverlap_reference")):
        block("cost_scope_unknown", "cost_scope", "Document all incremental overhead and non-overlapping allocations; do not add phase and service views of the same spend.")
    decisions = evidence["decisions"]
    if not isinstance(decisions, list) or not isinstance(evidence["alternatives"], list):
        raise Invalid("decisions and alternatives must be lists")
    decision_ids = set()
    for i, d in enumerate(decisions):
        exact(d, {"id", "event_id", "kind", "observed_at", "acted_at", "state_reference", "marginal_cost_reference"})
        identity(d["id"])
        if d["id"] in decision_ids:
            block("duplicate_decision", f"decisions/{i}", "Use unique decision identities.")
        decision_ids.add(d["id"])
        if d["event_id"] not in ids or d["kind"] != "pre_action" or not isinstance(d["state_reference"], str) or not d["state_reference"].strip():
            block("pre_action_unknown", f"decisions/{i}", "Supply a run-bound pre-action snapshot; terminal retry/escalation diagnostics are insufficient.")
        try:
            a, b = (datetime.fromisoformat(d[k]) for k in ("observed_at", "acted_at"))
            if a.utcoffset() is None or b.utcoffset() is None or a > b:
                raise ValueError()
        except (ValueError, TypeError):
            block("temporal_order", f"decisions/{i}", "Supply timezone-aware observation/action timestamps in causal order.")
        if not isinstance(d["marginal_cost_reference"], str) or not d["marginal_cost_reference"].strip():
            block("marginal_cost_unknown", f"decisions/{i}", "Supply incremental information/intervention cost evidence; aggregate expenditure is insufficient.")
    if evidence["comparison"] == "state_aware" and not decisions:
        block("decisions_missing", "decisions", "Supply authenticated decision-boundary records before state-aware comparison.")
    if evidence["comparison"] == "state_aware" and {d["event_id"] for d in decisions} != ids:
        block("decision_coverage", "decisions", "Bind pre-action records to every compared attempt; incomplete state coverage remains unknown.")
    for i, a in enumerate(evidence["alternatives"]):
        exact(a, {"decision_id", "observed", "same_state_reference", "outcome_reference"})
        if a["decision_id"] not in decision_ids or a["observed"] is not True or not all(isinstance(a[k], str) and a[k].strip() for k in ("same_state_reference", "outcome_reference")):
            block("unsupported_alternative", f"alternatives/{i}", "Supply observed same-state continuation/outcome evidence; do not invent counterfactual branches.")
    return dict(schema=1, status="missing_evidence" if reasons else "prerequisites_attested", comparison=evidence["comparison"],
                unique_tasks=len(manifest["tasks"]), execution_rows=len(events),
                declared_source_groups=len(set(groups.values())) if groups and all(isinstance(v, str) for v in groups.values()) else None,
                certified_independent_groups=None, reasons=reasons, matched_evaluation=report,
                evidence_sha256=fingerprint(evidence),
                limitations="Caller attestations are not authenticated by this checker. No independence, equal-quality, causal or savings certification. State-aware checks do not evaluate a policy.")
