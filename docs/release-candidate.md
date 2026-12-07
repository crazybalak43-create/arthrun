# Integrated v0.1.0rc1 verification

Personal-launch addendum: the code/research verification below predates the metadata-only identity update. No engine/test/research bytes changed and no completed software was rebuilt. Root attribution and source distribution metadata now name Varun Danewa / arthrun. The first official GitHub release will be source-only; prior built artifacts remain historical, and their old hashes are not claimed for the updated source. Current signup/publication steps are in first-launch.md.

Executed locally on 2026-12-06, Windows/CPython 3.12.14. The public research ZIP is now integrated; the earlier transfer blocker is resolved. No push, remote creation or release has occurred. The original 0.1.0 artifacts and earlier pre-integration RC bundle remain separate historical outputs; the final publication bundle/artifacts are newly rebuilt from this integrated tree.

## Research integrity

Expected and received ZIP SHA256: `6d9b31a545915b97da5bd4b09435202843dbcd9b12bc80929de11aecd17eb5f0`. All 32 original export files and the internal manifest verified. The integrated evidence matches the preserved ZIP, including frozen source/protocol, task manifest, original verifiers, sanitized provider records, price facts, budget logs and original results. All 11 files covered by frozen/freeze.json still match their frozen hashes. The full public export remains unchanged in research/packages/.

Verification commands (the received download was checked first; the preserved identical ZIP is used below):

```powershell
& work\venv\Scripts\python.exe outputs\token-guard\tools\verify_research_package.py outputs/token-guard/research/packages/token_guard_public_research_asset.zip
& work\venv\Scripts\python.exe outputs\token-guard\tools\check_research.py
```

The checker executes only the original offline audit and original integrity suite on a disposable copy with outbound socket calls blocked before research imports. **8/8 research tests pass**. Recomputed: USD 0.0042504 usage-derived API expenditure, 24.693396226415...% raw-to-minimized API reduction, 0% incremental C/B advantage, 24 correct arm-checkpoint results. Four unique task IDs each have two rounds: eight checkpoints per arm. Distinct IDs do not establish statistical independence, quality equivalence or fully loaded advantage. No live runner was loaded or executed.

## Software regression and demo

From repository root:

```powershell
& ..\..\work\venv\Scripts\python.exe -m unittest discover -s tests -v
& ..\..\work\clean-venv\Scripts\python.exe -m unittest discover -s tests -q
& ..\..\work\venv\Scripts\token-guard.exe --output ..\publication-demo
& ..\..\work\clean-venv\Scripts\token-guard.exe --output ..\publication-wheel-demo
```

Software/transfer suite: **77 passed** with optional LiteLLM, separately from the eight research tests. Clean installed wheel: **65 passed, 12 optional LiteLLM skips**. The invented demo reports agree exactly between editable and clean-wheel installs. No raw live records are used as the demo's invented results.

## Packaging and extraction

Actual workspace-root commands:

```powershell
$env:UV_CACHE_DIR = Join-Path (Get-Location) 'work\uv-cache'
uv build --offline --python work\venv\Scripts\python.exe --out-dir outputs\publication-ready\artifacts outputs\token-guard
uv pip install --offline --reinstall --no-deps --python work\clean-venv\Scripts\python.exe outputs\publication-ready\artifacts\token_guard_eval-0.1.0rc1-py3-none-any.whl
```

The wheel, source distribution and publication repository ZIP build successfully. Source packaging includes the original research tree and ZIP; the wheel remains core library/demo only. Archive inspection checks current source bytes, nested research ZIP manifest/content, evidence byte identity, expected file inventory and SHA256 hashes. The publication bundle is extracted to a fresh temporary directory, all manifest hashes verified, and the clean-wheel software tests, offline demo and original eight research tests are rerun there. Extracted source-distribution research reproduction is checked separately. Receipts and actual test logs accompany the bundle.

## Secrets, claims and legal/naming review

```powershell
& ..\..\work\venv\Scripts\python.exe tools/audit.py
```

Source/text and decoded/nested-archive scans have no secret/unsupported-claim findings. Manual review checked the actual public input/response schema, redaction receipt, license/provenance, truthful quality/cost wording, AI-assistance disclosure and the naming collision. The original price-page snapshot and private provider log are absent. No restricted dataset was added. Hash and heuristic scans establish scoped integrity/checks, not universal secret absence or legal title. See owner-review.md and THIRD_PARTY.md for exact conclusions and owner-attestation items.

## Publication status and genuine remaining dependencies

The final README, GitHub description/topics, prerelease notes, hash manifests and exact gated publication procedure are ready. The research-transfer blocker is resolved. Hosted CI is configured but cannot be claimed to pass before an authorized push. Owner account/organization selection, rights-holder notice/authority confirmation, authenticated creation permission and explicit publication approval remain human/account dependencies. GitHub CLI is not currently installed in this shell; its future installation/authentication is a publication prerequisite, not a software test blocker. No PyPI upload is proposed.

Historical archive integration and further differentiation research are not prerequisites for this honest, scoped engineering prerelease. No new live experiment or unrelated feature is needed. Gates 1 and 2 remain closed; protected look counter remains 8; protected holdouts were not accessed; no new paid calls occurred.
