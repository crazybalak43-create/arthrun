# Review an AI workflow cost change

Arthrun complements the routing and observability tools already running your
workflow. It does not make model calls. Its review checks whether a proposed
change can meet a conditional cost threshold at the same supplied acceptance.

## First run
From any directory after installing the package, run:
```sh
arthrun quickstart --output arthrun-starter
arthrun review --folder arthrun-starter
```
Quickstart creates a new folder only. Review intentionally exits 3 for the
example. Expected decision: conditional_fail. Two attempts reconcile; one has
different logged estimates. The conditional baseline cost is USD 0.12 and the
candidate cost is USD 0.15–0.19. All prices and records are invented.

## Your evidence
Make a separate copy of the folder and replace all three inputs. Do not reuse
invented task hashes, rates, zero costs or attestations. The supported schemas
are precise, not generic exports:
- `gateway.jsonl`: scoped standard-logging JSONL, one physical send per record.
- `observations.jsonl`: matching Langfuse observations_v2 generation records.
- `contract.json`: independent inventory, exact model/revision & usage mappings,
  disjoint tariff intervals, matched task and verifier identities, per-attempt
  overhead and terminal acceptance, quality floor and minimum saving.
Use [expenditure reconciliation](expenditure-assurance.md) to map fields and
review source completeness. Ensure retries and fallbacks are individually
captured, pricing justified, and unknown costs not filled with zero. Remove
the synthetic marker only once the invented records have all been replaced.

```sh
arthrun review --folder my-evidence --json > report.json
```
The JSON includes original assess fields and SHA-256 input receipts, plus a
starter_example flag (marker or exact bundled fixture). False does not certify
real data. The default text report summarizes the same assessment. Exit 0 is
conditional pass, 2 is invalid or unreconciled evidence, 3 is a rejected or
undetermined candidate. For legacy automation, `arthrun assess` is unchanged.

No output is a realized customer saving or proof of equivalent quality. The
assessor assumes complete independently reviewed evidence; it does not
authenticate invoices, infer absent attempts, provide production routing or
prove a statistical confidence bound. A conditional pass still requires an
independent quality, cost and deployment review.
