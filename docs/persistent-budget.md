# Persistent budget protection

```python
from token_guard.global_budget import GlobalBudget

guard = GlobalBudget.create("budget.sqlite", "1.00")  # create once, exclusively
guard.reserve("physical-001", "0.10", bounds_verified=True)
# Only after reserve returns: send once using enforced provider caps.
guard.settle("physical-001", "0.08")
print(guard.snapshot())
```

Open an existing ledger with `GlobalBudget("budget.sqlite")`; a missing file is
never recreated silently. Reservations commit atomically with SQLite
`BEGIN IMMEDIATE` and `synchronous=FULL`. Independent local processes serialize
against the same ledger. A request ID remains used after settlement. A duplicate
reservation never grants permission to dispatch again. Unknown, conflicting or
over-bound settlement persists a blocked state and retains unresolved exposure.
Crash and restart retain holds; there is no automatic expiration, release or
resend. Snapshot amounts use integer units of 10^-12 USD.

This is an experimental single-host lifetime budget. The caller must supply a
verified upper bound for the entire execution, including retries, verification,
provider tokenization and all fees, and enforce those bounds at the actual send
boundary. An unenforceable estimate is not a valid reservation ceiling. All sends
must use the same trusted local ledger. No distributed control, remote exactly-once
execution, administrator tamper resistance, network interception or production
financial guarantee is claimed. Separate capture/budget ledgers are not one atomic
transaction: reserve first, register second, and retain the hold on ambiguity.

The legacy in-memory `BudgetGuard` is preserved with its existing API and scope.
