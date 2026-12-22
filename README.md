# Arthrun — AI workflow economics

Arthrun independently verifies, reconciles and evaluates the complete economics of AI workflows, including retries, quality, pricing uncertainty and budget exposure.

This project, historically researched as **Token Guard**, complements LiteLLM's routing, caching, budgets and spend tracking. It records request attempts, validates matched task populations, and compares fully loaded cost per verified successful task. It does not route requests or infer savings from unobserved alternatives.

**v0.1.0rc2 is an engineering preview.** It includes an invented software demonstration and a separate frozen live research record. The live pilot demonstrates minimization; its implementation-equivalent comparators do not establish TG-specific differentiation.

## Quickstart: review an AI workflow cost change

Install from a clone or the source archive (Python 3.11+):

```sh
python -m pip install .
arthrun quickstart --output arthrun-starter
```

The command works from any directory after installation, including a wheel
installation. It writes three **invented** example inputs into a new folder,
reconciles the two recorded attempts and prints the decision in plain English.
The example deliberately rejects a cheaper-looking candidate: conditional
cost is USD 0.15–0.19 versus USD 0.12 baseline. No credentials are needed.

To review your own matched records, copy the folder, replace all three inputs
using the documented schemas and remove the synthetic marker only after
replacing the invented evidence:

```sh
arthrun review --folder my-evidence
arthrun review --folder my-evidence --json
```

The folder needs LiteLLM standard-logging JSONL, Langfuse observations_v2 JSONL,
and a caller-reviewed contract binding every physical attempt to the same
task and acceptance evidence. See [review workflow](docs/review-workflow.md).
Existing automatic routing, caching and monitoring stay in place. The review
returns exit 0 only for a conditional pass, 2 for invalid or unreconciled
evidence and 3 when the candidate cannot be approved on the supplied evidence.
This is an offline financial assessment, not an invoice or release
certification. The synthetic quickstart itself returns 0 when its expected
rejection was reproduced correctly.

## Install and run

Python 3.11+. The core has no runtime dependencies. From a clone or extracted source archive:

```sh
python -m venv .venv
# PowerShell: .\.venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate
python -m pip install .
token-guard
```

`token-guard` runs offline, without provider credentials. It writes a synthetic report, request ledger JSONL and SQLite database to `demo-output/`. Repeated ingestion is idempotent. Choose another directory with `token-guard --output another-directory`.

```sh
python -m unittest discover -s tests -v
python tools/check_research.py
```

The second command verifies the preserved public ZIP and integrated evidence, then runs the original offline research audit and eight integrity tests on a disposable copy with outbound socket calls blocked. It never executes the archived live runner or writes to the frozen research tree. A wheel installs the evaluation library and demo; use the repository or source archive for the research evidence and development tests.

Optional LiteLLM adapter: `python -m pip install -c constraints-litellm.txt '.[litellm]'`. Only SDK **1.80.0** is contract-tested, using real SDK classes and mock completions. This historical compatibility baseline is not a recommendation to downgrade a production gateway. Streaming, internal retries/fallbacks and broader provider billing require additional integration work. See [adapter contract](docs/litellm.md).

## Import Langfuse exports offline

After installation, `arthrun-import-langfuse` converts supported enriched JSONL or
gzip exports into matched evidence bundles and reports readiness blockers. It can
follow local completed-export manifests, check file sizes/counts, and retain
retries and unknown costs. See the [worked example and limitations](docs/langfuse.md).
This engineering preview is tested with constructed fixtures, not a genuine
customer export. It does not certify savings or equal quality.

## Economic assurance in five minutes

Use Arthrun to reconcile finance and observability records, explain retry and
verification expenditure, detect missing quality evidence, and retain conservative
budget exposure across process crashes. It complements LiteLLM and Langfuse.

From a source checkout, after the installation above:

```sh
arthrun demo --output assurance-demo
arthrun quality examples/assurance/quality-bundle.json examples/assurance/quality-sidecar.json
arthrun assess --gateway examples/assurance/gateway.jsonl --observations examples/assurance/observations.jsonl --contract examples/assurance/contract.json
```

The first two commands succeed on invented fixtures. The last intentionally
returns exit **3**, reporting `conditional_fail`: baseline 0.12 USD versus a
candidate interval of 0.15–0.19 USD. Its two logged point estimates are estimates,
not settled charges. Example files ship in the source distribution; the wheel
contains the library and its self-contained `arthrun demo`.

One invented equal-quality workflow illustrates why API price alone is incomplete:

| Policy | Initial API USD | Retry API USD | Verification USD | Total USD |
|---|---:|---:|---:|---:|
| Baseline | 0.10 | 0 | 0.01 | 0.11 |
| Candidate | 0.06 | 0.04 | 0.03 | 0.13 |

The candidate's API expenditure is 0.10 USD after its retry, while its total is
higher. These invented amounts demonstrate accounting, not observed savings.

`arthrun` is the unified CLI. Existing `token-guard` and
`arthrun-import-langfuse` commands and `token_guard` imports remain supported.

| Capability | Interface and scope |
|---|---|
| Matched economic evaluation | `token_guard.evaluate.compare`; one frozen manifest snapshot |
| Persistent budget | `GlobalBudget`; atomic local reservations, retained unresolved exposure |
| Native reconciliation | `arthrun reconcile`; one physical execution counted once across sources |
| Quality and expenditure checks | `arthrun quality`; planned trials, critical criteria, latency, invoices and snapshots |
| Bounded costs and tariffs | `arthrun bounds`, `arthrun assess`; conditional intervals and abstention |
| Experimental capture | `arthrun capture`; durable registration and completeness before assessment |

Read [expenditure reconciliation](docs/expenditure-assurance.md),
[persistent budgets](docs/persistent-budget.md), [quality assurance](docs/quality-assurance.md),
[uncertainty](docs/uncertainty.md) and [experimental capture](docs/durable-capture.md).
For LiteLLM, retain the existing [callback contract](docs/litellm.md); native
reconciliation separately requires scoped standard-logging JSONL and a reviewed
physical-attempt inventory. For Langfuse, use the existing [offline importer](docs/langfuse.md)
or the documented observations_v2 subset. Explicit correlation metadata must be
instrumented and verified independently; a logical callback does not enumerate
hidden physical retries.

## Evidence and preview limits

Measured usage, reconstructed expenditure, modeled replay, estimates and
caller-attested invoice allocations remain distinct. Missing expenditure stays
unknown. Conditional price bounds are externally justified assumptions; hashes
commit supplied evidence without authenticating its source or chronology.

The [rc2 qualification record](docs/release-notes-v0.1.0rc2.md) reports tests,
local evaluator timings, pinned source comparisons and SDK component probes.
Equally informed conventional endpoint optimization matches the interval math.
No overall superiority over LiteLLM or Langfuse, actual customer savings or
production readiness is established. Independent **1% net realized savings**
remains the objective; **15%** is a separate ambition.

Persistent budget/capture are single-host APIs with trusted local storage and
caller-enforced bounds. They do not intercept production traffic. Internal retries
must be disabled or individually captured. Capture and budget ledgers are separate
transactions, and ambiguity retains exposure. The real SDK qualification uses
loopback mocks; deployed gateway, Langfuse server and genuine export integration
remain unqualified. Baseline-only production dispatch remains the rule.

## What it evaluates

- Request-level model/usage/cache accounting, explicit retries, workflow identity and verifier outcomes.
- Provider, verification, human, tool and infrastructure cost; unknown cost stays unknown.
- Exact task-manifest binding, complete matched populations and cost per verified success.
- Separate measured usage, reconstructed expenditure, modeled replay, estimate and caller-attested invoice evidence.
- Conservative all-attempt BudgetGuard reservations, with blocking on unknown settlement or breached bounds.
- Shadow opportunities with `action_taken=false` and counterfactual savings `null`.

The legacy BudgetGuard remains single-process and in-memory. The separate experimental GlobalBudget persists reservations across local processes and restarts; see its enforceable-bound and single-host limitations above. This is not a production financial control plane.

## Invented software example

| Policy | Attempts | Verified successes / tasks | Fully loaded USD | USD per verified success |
|---|---:|---:|---:|---:|
| Baseline | 3 | 3 / 3 | 0.0129 | 0.0043 |
| Candidate | 4 | 2 / 3 | 0.0102 | 0.0051 |

All observations, verifier outcomes and prices in this demo are invented. Lower total expenditure accompanies fewer successful tasks and higher cost per success. These values demonstrate accounting behavior, not observed model performance or commercial savings.

## Frozen live pilot: TG-FRESH-P1-001

The bundled [research record](research/TG-FRESH-P1-001/README.md) preserves the protocol, executed source, task manifest, verifiers, sanitized provider records, price facts, budget logs and hashes. Its received ZIP SHA256 is `6d9b31a545915b97da5bd4b09435202843dbcd9b12bc80929de11aecd17eb5f0`. The offline audit and **eight research integrity tests have been rerun locally**; the integrated evidence remains byte-identical to that export.

| Arm | API calls | Usage-derived API USD | Correct checkpoints |
|---|---:|---:|---:|
| A: raw observations | 8 | 0.0016960 | 8 / 8 |
| B: conventional minimization | 9 | 0.0012772 | 8 / 8 |
| C: TG economic prototype | 9 | 0.0012772 | 8 / 8 |

Total API expenditure reconstructed from provider usage and applicable price facts: **$0.0042504**. B and C each used **24.693396% less API expenditure than A** in this pilot; C's incremental API-cost advantage over B was **0%**. This is API accounting, not verified invoice settlement or validated fully loaded savings.

There are **four distinct trajectory identities**, each with two correctness checkpoints per arm. Checkpoints within a trajectory are dependent; the manifest does not establish statistical independence or eight independent tasks. B and C use the same economic inequality, state handling and retrieval paths, and their recorded requests match. Query projection also prevents this design from isolating the retention rule's API-cost effect.

**Classification: successful live minimization demonstration; insufficiently informative test of TG-specific differentiation.** Statistical quality equivalence, a proprietary moat and commercial differentiation were not established. The deletion trajectory required an extra inference turn and cost more than raw observations. See [analysis](research/TG-FRESH-P1-001/ANALYSIS.md) and [research integration](docs/research-integration.md). Do not execute `research/TG-FRESH-P1-001/frozen/run.py`, repeat the scored experiment or tune this frozen record.

## Architecture

```text
Explicit attempt / optional LiteLLM callback
            |
     strict Event + Usage + Price
            |
     SQLite execution ledger ---- external verifier outcome / cost allocation
            |
     matched manifest validator
            |
     economic comparison + shadow opportunity records

BudgetGuard: reserve a conservative bound before caller dispatch
Frozen research: separate evidence tree, checked on disposable copies
```

`core.py` defines schemas and decimal USD arithmetic; `ledger.py` stores observations and immutable attachments; `evaluate.py` checks matched comparisons; `budget.py` reserves bounded cost; `litellm_adapter.py` logs supported SDK callbacks; `shadow.py` records observations only. Task hashes, dataset/workflow/execution/verifier revisions and both policy revisions bind each event. Missing tasks, retry gaps, incomplete verification, missing prices and uncertain costs block comparison.

See [methodology](docs/methodology.md), [limitations](docs/limitations.md), [release verification](docs/release-candidate.md) and [release notes](docs/release-notes-v0.1.0rc1.md). The demo source is a complete library example. The live multi-turn study is audited separately; unknown overhead is not zero-filled to force it into a fully loaded comparison.

## License and provenance

Original project source, documentation and invented fixture: [MIT](LICENSE), with copyright notice **2026 Varun Danewa**. Historical research notices remain unchanged. Preserve the research package's [license](research/TG-FRESH-P1-001/LICENSE) and [provenance](research/TG-FRESH-P1-001/PROVENANCE.md); this repository's MIT notice does not relicense provider documentation or third-party material. No restricted dataset, private provider log or full price-page snapshot is included. See [licensing and naming review](docs/owner-review.md) and [third-party inventory](THIRD_PARTY.md).

Development and release preparation used AI assistance (Codex). Recorded automated checks are execution evidence. The source-only prerelease retains the documented engineering-preview limitations. Token Guard is the historical research codename; it is not a registered company or claimed trademark. Personal repository: `crazybalak43-create/arthrun`; source distribution metadata: `arthrun`; existing import: `token_guard`; existing CLI: `token-guard`. The legacy import and CLI are preserved to keep the completed implementation unchanged. This project is unaffiliated with the unrelated Token-Guard hallucination-control project.

Selected public engineering from the cumulative archive is integrated; private historical research remains excluded. Protected holdouts were not accessed; Gates 1 and 2 remain closed; protected look counter remains **8**. No new paid calls were made for integration.

## Maintainer and release

Maintainer: **Varun Danewa**, India. Arthrun is a personal open-source project;
**Token Guard** is its historical research codename. No company incorporation or
registered trademark is claimed. This is a **source-only v0.1.0rc2 prerelease**;
historical wheels are not relabeled or redistributed as new Arthrun binaries.
The `token_guard` import and `token-guard` CLI remain stable legacy identifiers.

See [rc2 release notes](docs/release-notes-v0.1.0rc2.md) and
[research status](docs/research-status.md) for exact evidence and limits.

## Evidence-readiness preflight

`token-guard --readiness examples/readiness.json` checks an invented evidence bundle using the existing matched evaluator plus provenance, source-group, cost-scope and decision-time prerequisites. It returns actionable missing-evidence reasons, not a score or savings certificate. See [evidence readiness](docs/evidence-readiness.md) for the contract and telemetry export limitations. The example is supplied in the source checkout, not as private research data.
