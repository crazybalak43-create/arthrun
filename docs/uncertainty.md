# Economic decisions under uncertainty

`token_guard.bounded_cost.bounded_compare` accepts separate referenced bounds for
unknown overhead and reuses matched-manifest, retry and cost validation. It reports
conservative cost/savings ranges, quality blocking and explicit uncertainty.

`arthrun assess --gateway ... --observations ... --contract ...` connects exact
native record reconciliation to a basic shared tariff interval check. One tariff
identity means the same unknown rate across its attempts. Distinct tariff IDs vary
independently. The contract must justify that sharing externally. Bounds are never
inferred from disagreement between LiteLLM and Langfuse point estimates.

Results are `conditional_pass`, `conditional_fail`, `uncertain`, quality blocking,
or invalid/reconciliation blocking. A conditional pass is subject to the supplied
complete attempt inventory, matched recorded outcomes, positive success floor,
fixed nonoverlapping overhead and justified tariff bounds. It is not dispatch
authorization, statistical quality equivalence, invoice authentication or realized
customer savings. `runtime_sha256` in this preview binds the task input digest,
not the executable/configuration. Record executable revisions separately.

```sh
arthrun assess --gateway examples/assurance/gateway.jsonl --observations examples/assurance/observations.jsonl --contract examples/assurance/contract.json
```

This invented example intentionally returns exit 3: baseline cost 0.12 USD,
candidate interval 0.15–0.19 USD despite lower logged point estimates. Exit 0 is a
conditional pass; exit 2 invalid/reconciliation-blocked; exit 3 other non-pass.
The underlying `tariffs` and `bounds` commands are descriptive diagnostic commands
whose exit 0 means successful computation, not approval; always inspect status.

Equally informed conventional interval/endpoint optimization reproduces the
mathematical result. This release makes no mathematical novelty or overall
competitive superiority claim. Independent 1% net realized savings and the
separate 15% ambition remain research objectives.
