"""Deterministic, synthetic-only example; does not call an AI provider."""
import argparse
from importlib.resources import files
import json
from pathlib import Path
from .core import Event, Price, fingerprint
from .evaluate import compare
from .ledger import Ledger
from .shadow import opportunity


def load_example():
    data = json.loads(files("token_guard").joinpath("example.json").read_text(encoding="utf-8"))
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", default="demo-output")
    parser.add_argument("--readiness", metavar="FILE", help="Check evidence prerequisites for an exported manifest/events/prices/evidence JSON bundle")
    args = parser.parse_args()
    if args.readiness:
        from .readiness import readiness
        bundle = json.loads(Path(args.readiness).read_text(encoding="utf-8"))
        prices = {(p["model"], p["revision"]): Price(**p) for p in bundle["prices"]}
        report = readiness(bundle["manifest"], [Event.from_dict(e) for e in bundle["events"]], prices, bundle["evidence"])
        print(json.dumps(report, indent=2))
        return 2 if report["reasons"] else 0
    data = load_example()
    target = Path(args.output)
    target.mkdir(parents=True, exist_ok=True)
    manifest = data["manifest"]
    prices = {(p["model"], p["revision"]): Price(**p) for p in data["prices"]}
    ledger = Ledger(target / "ledger.sqlite3")
    try:
        for obj in data["events"]:
            obj = dict(obj, manifest_sha256=fingerprint(manifest))
            ledger.append(Event.from_dict(obj))
        report = compare(manifest, ledger.evaluation_events(), prices)
        report["data_label"] = "SYNTHETIC EXAMPLE — invented task usage and prices; no historical results"
        report["shadow"] = [opportunity(e) for e in ledger.events()]
        report["research_state"] = dict(historical_integration="pending: archives not available",
                                        gate_1="closed", gate_2="closed", protected_look_counter=8,
                                        protected_holdouts_accessed=False)
        (target / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        (target / "ledger.jsonl").write_text("".join(json.dumps(e.to_dict(), sort_keys=True) + "\n" for e in ledger.events()), encoding="utf-8")
        print(json.dumps(report, indent=2))
    finally:
        ledger.close()


if __name__ == "__main__":
    raise SystemExit(main())
