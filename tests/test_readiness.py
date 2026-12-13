import copy
import json
from pathlib import Path
import unittest
from token_guard.core import Event, Price, Invalid
from token_guard.readiness import readiness

class ReadinessTests(unittest.TestCase):
    def setUp(self):
        self.b = json.loads((Path(__file__).parents[1]/"examples/readiness.json").read_text())
    def run_check(self):
        b=self.b
        return readiness(b["manifest"], [Event.from_dict(e) for e in b["events"]], {(p["model"],p["revision"]):Price(**p) for p in b["prices"]}, b["evidence"])
    def codes(self): return {x["code"] for x in self.run_check()["reasons"]}
    def decision(self):
        self.b["evidence"]["comparison"]="state_aware"
        self.b["evidence"]["decisions"]=[dict(id="d"+str(i+1),event_id=e["event_id"],kind="pre_action",observed_at="2026-01-01T00:00:00+00:00",acted_at="2026-01-01T00:00:01+00:00",state_reference="invented-state",marginal_cost_reference="invented-cost") for i,e in enumerate(self.b["events"])]
    def test_complete_static_positive(self):
        r=self.run_check();self.assertEqual(r["status"],"prerequisites_attested");self.assertIsNone(r["certified_independent_groups"])
    def test_complete_state_positive(self):
        self.decision();self.assertFalse(self.codes())
    def test_repeats_not_tasks(self):
        r=self.run_check();self.assertGreater(r["execution_rows"],r["unique_tasks"])
    def test_duplicate_execution(self):
        e=self.b["evidence"];e["executions"].append(copy.deepcopy(e["executions"][0]));self.assertIn("duplicate_execution",self.codes())
    def test_duplicate_ledger(self):
        self.b["events"].append(copy.deepcopy(self.b["events"][0]));self.assertIn("matched_evaluation",self.codes())
    def test_historical_hash(self):
        self.b["evidence"]["executions"][0]["runtime_sha256"]=None;self.assertIn("runtime_identity",self.codes())
    def test_historical_labels(self):
        self.b["evidence"]["executions"][0]["runtime_label_revision"]="other";self.assertIn("historical_labels",self.codes())
    def test_cross_policy_label_revisions(self):
        task = next(iter(self.b["manifest"]["tasks"]))
        policies = {e["event_id"]: e["policy"] for e in self.b["events"]}
        for row in self.b["evidence"]["executions"]:
            if row["task"] == task and policies[row["event_id"]] == "candidate":
                row["label_revision"] = row["runtime_label_revision"] = "invented-v2"
        codes = self.codes()
        self.assertIn("comparison_labels", codes)
        self.assertNotIn("historical_labels", codes)
    def test_distinct_tasks_may_have_distinct_labels(self):
        for row in self.b["evidence"]["executions"]:
            row["label_revision"] = row["runtime_label_revision"] = "labels-" + row["task"]
        self.assertFalse(self.codes())
    def test_consistent_revised_labels_for_one_task(self):
        task = next(iter(self.b["manifest"]["tasks"]))
        for row in self.b["evidence"]["executions"]:
            if row["task"] == task:
                row["label_revision"] = row["runtime_label_revision"] = "invented-v2"
        self.assertFalse(self.codes())
    def test_separate_comparisons_preserve_reference_identities(self):
        original = copy.deepcopy(self.b)
        self.assertFalse(self.codes())
        for row in self.b["evidence"]["executions"]:
            row["label_revision"] = row["runtime_label_revision"] = "separately-scored-v2"
        rescored = copy.deepcopy(self.b)
        self.assertFalse(self.codes())
        self.assertEqual(self.b, rescored)
        self.b = copy.deepcopy(original)
        self.assertFalse(self.codes())
        self.assertEqual(self.b, original)
    def test_retry_label_revision_must_match_task(self):
        retry = next(e for e in self.b["events"] if e["attempt"] > 0)
        row = next(r for r in self.b["evidence"]["executions"] if r["event_id"] == retry["event_id"])
        row["label_revision"] = row["runtime_label_revision"] = "invented-retry-v2"
        self.assertIn("comparison_labels", self.codes())
    def test_quality_unknown(self):
        self.b["evidence"]["quality_verification"]=None;self.assertIn("quality_unknown",self.codes())
    def test_quality_difference(self):
        self.b["events"][0]["verification"]="failed";self.assertIn("quality_outcomes_differ",self.codes())
    def test_missing_overhead(self):
        self.b["events"][0]["overhead"]["human"]=None;self.assertIn("matched_evaluation",self.codes())
    def test_unknown_provider_cost(self):
        self.b["events"][0]["provider_cost"]=None;self.assertIn("matched_evaluation",self.codes())
    def test_overlap_unknown(self):
        self.b["evidence"]["cost_scope"]["nonoverlap_reference"]=None;self.assertIn("cost_scope_unknown",self.codes())
    def test_missing_cost_category(self):
        del self.b["events"][0]["overhead"]["human"]
        with self.assertRaises(Invalid):self.run_check()
    def test_terminal_retry_diagnostic(self):
        self.decision();self.b["evidence"]["decisions"][0]["kind"]="terminal_diagnostic";self.assertIn("pre_action_unknown",self.codes())
    def test_reversed_time(self):
        self.decision();self.b["evidence"]["decisions"][0]["acted_at"]="2025-01-01T00:00:00+00:00";self.assertIn("temporal_order",self.codes())
    def test_naive_time(self):
        self.decision();self.b["evidence"]["decisions"][0]["observed_at"]="2026-01-01T00:00:00";self.assertIn("temporal_order",self.codes())
    def test_marginal_unknown(self):
        self.decision();self.b["evidence"]["decisions"][0]["marginal_cost_reference"]=None;self.assertIn("marginal_cost_unknown",self.codes())
    def test_unsupported_counterfactual(self):
        self.decision();self.b["evidence"]["alternatives"]=[dict(decision_id="d1",observed=False,same_state_reference=None,outcome_reference=None)];self.assertIn("unsupported_alternative",self.codes())
    def test_groups_missing(self):
        self.b["evidence"]["groups"]={};self.assertIn("group_coverage",self.codes())
    def test_independence_unknown(self):
        self.b["evidence"]["group_certification"]=None;self.assertIn("independence_unknown",self.codes())

    def test_decision_coverage(self):
        self.decision();self.b["evidence"]["decisions"].pop();self.assertIn("decision_coverage",self.codes())

    def test_overlapping_provider_category(self):
        self.b["events"][0]["overhead"]["provider"]=self.b["events"][0]["provider_cost"]
        with self.assertRaises(Invalid):self.run_check()
    def test_non_string_group(self):
        task=next(iter(self.b["evidence"]["groups"]))
        self.b["evidence"]["groups"][task]=[]
        self.assertIn("group_coverage",self.codes())
    def test_matched_counts_different_task_outcomes(self):
        policies=list(self.b["manifest"]["policies"])
        tasks=list(self.b["manifest"]["tasks"])
        for e in self.b["events"]:
            if e["terminal"] and ((e["policy"]==policies[0] and e["task"]==tasks[0]) or (e["policy"]==policies[1] and e["task"]==tasks[1])):
                e["verification"]="failed"
        self.assertIn("task_quality_mismatch",self.codes())

    def test_swapped_provenance_task(self):
        row=self.b["evidence"]["executions"][0]
        other=next(t for t in self.b["manifest"]["tasks"] if t!=row["task"])
        row["task"]=other
        row["source_sha256"]=row["runtime_sha256"]=self.b["manifest"]["tasks"][other]
        self.assertIn("event_task_binding",self.codes())
