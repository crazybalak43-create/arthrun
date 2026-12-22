"""Review a matched economic evidence folder without credentials or network calls."""
import argparse
import hashlib
from importlib.resources import files
import json
from pathlib import Path
from .native_tariff import assess_files, exit_status

ACTIONS = {
    "conditional_pass": "Conditional threshold met. Independently validate invoices, evidence completeness and quality before any rollout.",
    "conditional_fail": "Do not approve this change on the supplied economics; investigate retries, cache charges and verification costs.",
    "uncertain": "Do not approve yet; narrow the tariff intervals or reconcile the actual charge.",
    "quality_blocked": "Do not approve; resolve task-level acceptance differences before comparing cost.",
    "quality_floor_blocked": "Do not approve; the independently supplied acceptance count is below the required floor.",
    "baseline_lower_zero": "Do not claim a percentage saving; establish a positive baseline cost.",
    "reconciliation_blocked": "Do not approve; correct missing, extra or conflicting attempt records.",
    "invalid_evidence": "Do not approve; check the three required files and their schema.",
}

def review_folder(folder):
    return assess_files(folder/'gateway.jsonl',folder/'observations.jsonl',folder/'contract.json')


def is_starter(folder, result):
    # Preserve the invented-fixture label even if the operator removes the marker.
    if (folder/'SYNTHETIC_EXAMPLE.txt').exists():
        return True
    assets=files('token_guard').joinpath('starter')
    receipts=result.get('receipts',{})
    return all(receipts.get(key,{}).get('sha256') == hashlib.sha256(
        assets.joinpath(name).read_bytes()).hexdigest()
        for key,name in (('gateway','gateway.jsonl'),('observations','observations.jsonl'),('contract','contract.json')))


def render(result, *, example=False):
    status=result['status']
    lines=["Arthrun economic review"]
    if example:
        lines.append("INVENTED EXAMPLE — not customer evidence.")
    lines += [f"Decision: {status}", f"Next action: {ACTIONS.get(status, 'Do not approve; unrecognized decision.')}"]
    rec=result.get('reconciliation') or {}
    if 'reconciled_attempts' in rec and 'expected_attempts' in rec:
        lines.append(f"Reconciled attempts: {rec['reconciled_attempts']}/{rec['expected_attempts']}")
    issues=rec.get('issues',[])
    if issues:
        lines.append(f"Reconciliation issues: {len(issues)} (showing up to 10)")
        lines.extend("  "+json.dumps(item,ensure_ascii=True) for item in issues[:10])
    # Use JSON quoting for caller-provided identifiers (including control characters).
    for policy, bounds in (result.get('decision') or {}).get('cost_intervals_usd',{}).items():
        lines.append(f"Policy {json.dumps(policy)}: USD {bounds[0]} to {bounds[1]} (conditional)")
    savings=(result.get('decision') or {}).get('net_savings_interval_usd')
    if savings is not None:
        lines.append(f'Net savings interval: USD {savings[0]} to {savings[1]} (conditional)')
    for policy, count in result.get('verified_successes',{}).items():
        lines.append(f"Policy {json.dumps(policy)}: supplied verified successes {count}")
    if 'logged_estimates_differ_attempts' in result:
        lines.append(f"Attempts with different logged cost estimates: {result['logged_estimates_differ_attempts']}")
    lines.append("No authenticated invoice, realized savings, or deployment certification is asserted.")
    return "\n".join(lines)


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--folder',type=Path,required=True,help='gateway.jsonl, observations.jsonl and contract.json')
    parser.add_argument('--json',action='store_true',help='complete machine-readable assessment, including receipts')
    args=parser.parse_args(argv)
    result=review_folder(args.folder)
    example=is_starter(args.folder,result)
    print(json.dumps(result | {'starter_example': example},indent=2) if args.json else render(result,example=example))
    return exit_status(result)
