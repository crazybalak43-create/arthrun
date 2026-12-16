"""Matched finite-task comparison; reject incomplete populations and accounting."""
from collections import defaultdict
from copy import deepcopy
from decimal import Decimal
from .core import Invalid, Event, exact, identity, fingerprint, Price, decimal_context


def validate_manifest(m):
    exact(m, {"schema", "workflow", "dataset_revision", "verifier", "execution_revision", "tasks", "policies", "synthetic"})
    if type(m["schema"]) is not int or m["schema"] != 1 or type(m["synthetic"]) is not bool:
        raise Invalid("unsupported manifest")
    for key in ("workflow", "dataset_revision", "verifier", "execution_revision"):
        identity(m[key])
    if not isinstance(m["tasks"], dict) or not m["tasks"]:
        raise Invalid("empty task manifest")
    for key, digest in m["tasks"].items():
        identity(key)
        if not isinstance(digest, str) or len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
            raise Invalid("task content must have a SHA256 fingerprint")
    if not isinstance(m["policies"], dict) or len(m["policies"]) < 2:
        raise Invalid("at least two declared policies required")
    for policy, config in m["policies"].items():
        identity(policy)
        exact(config, {"revision", "description"})
        identity(config["revision"])
        if not isinstance(config["description"], str) or not config["description"].strip():
            raise Invalid("policy description required")


@decimal_context
def compare(manifest, events, prices):
    manifest = deepcopy(manifest)
    validate_manifest(manifest)
    manifest_sha256 = fingerprint(manifest)
    groups = defaultdict(list)
    ids = set()
    evidence = set()
    for original in events:
        e = Event.from_dict(original.to_dict())
        if e.event_id in ids:
            raise Invalid("duplicate event")
        ids.add(e.event_id)
        if (e.manifest_sha256 != manifest_sha256 or e.workflow != manifest["workflow"] or e.verifier != manifest["verifier"]
                or e.synthetic != manifest["synthetic"] or e.policy not in manifest["policies"]
                or e.task not in manifest["tasks"]):
            raise Invalid("event outside matched manifest")
        e.fully_loaded()
        if e.cost_evidence in {"reconstructed_expenditure", "modeled_replay"}:
            p = prices.get((e.model, e.price_revision))
            if not isinstance(p, Price) or p.model != e.model or p.revision != e.price_revision or e.usage is None:
                raise Invalid("missing exact model price revision or usage")
            from .core import money
            if money(e.provider_cost) != p.cost(e.usage):
                raise Invalid("declared expenditure differs from price reconstruction")
        evidence.add((e.usage_evidence, e.cost_evidence))
        groups[e.policy, e.task].append(e)
    if len(evidence) != 1:
        raise Invalid("mixed evidence requires separate comparisons")
    report = {}
    for policy in sorted(manifest["policies"]):
        total, passed, attempts = Decimal(0), 0, 0
        for task in manifest["tasks"]:
            rows = sorted(groups[policy, task], key=lambda e: e.attempt)
            if not rows or [e.attempt for e in rows] != list(range(len(rows))):
                raise Invalid("missing task or non-contiguous retries")
            if not rows[-1].terminal or any(e.terminal for e in rows[:-1]) or rows[-1].verification == "incomplete":
                raise Invalid("incomplete task verification or invalid terminal sequence")
            total += sum((e.fully_loaded() for e in rows), Decimal(0))
            passed += rows[-1].verification == "passed"
            attempts += len(rows)
        n = len(manifest["tasks"])
        report[policy] = dict(fully_loaded_usd=str(total), tasks=n, verified_successes=passed,
                              success_rate=str(Decimal(passed)/n), attempts=attempts,
                              cost_per_verified_success_usd=str(total/passed) if passed else None)
    return dict(manifest_sha256=manifest_sha256, synthetic=manifest["synthetic"],
                evidence=[list(e) for e in sorted(evidence)], policies=report,
                interpretation="Descriptive matched-task evaluation; no causal or commercial savings claim.")
