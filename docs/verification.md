# Local release verification

Historical record of the original pre-integration v0.1.0 build. The current integrated candidate is documented in [release-candidate.md](release-candidate.md). Earlier live-test/transfer statements below describe that original build's state only.

Executed on 2026-12-06, Windows, CPython 3.12.14. No remote CI results are claimed.

## Installation and packaging

Actual commands from the task workspace (the repository is `outputs/token-guard`):

```powershell
$env:UV_CACHE_DIR = Join-Path (Get-Location) 'work\uv-cache'
uv pip install --python work\venv\Scripts\python.exe -e outputs\token-guard litellm==1.80.0
uv build --offline --python work\venv\Scripts\python.exe --out-dir outputs\release outputs\token-guard
uv pip install --offline --python work\clean-venv\Scripts\python.exe --no-deps outputs\release\token_guard_eval-0.1.0-py3-none-any.whl
```

Installation, source-distribution build, wheel build and clean wheel installation succeeded. The clean environment has no LiteLLM. The wheel includes the synthetic fixture. The source archive includes documentation, tests and audit tooling. A separate artifact inspection checked archive members, matched wheel source bytes against the repository, scanned decoded archive content for secret/claim patterns, and recorded SHA256 hashes. Artifacts are in the sibling `release` directory of the local outputs.

The two virtual environments were created with an existing local uv-managed CPython 3.12.14 interpreter. For portable reproduction after obtaining the source, use the README's `python -m pip install .`, test and demo commands. No machine-specific interpreter path is required by the package.

## Automated tests

From the repository directory:

```powershell
& ..\..\work\venv\Scripts\python.exe -m unittest discover -s tests -v
& ..\..\work\clean-venv\Scripts\python.exe -m unittest discover -s tests -q
```

Full optional environment: **67 tests passed**, no skips. Clean wheel/core environment: **67 discovered, 55 passed, 12 optional LiteLLM tests skipped**, no failures. Tests cover malformed usage, missing/changed prices, costs inconsistent with prices, cached tokens, retries and retry gaps, missing tasks, manifest changes, mixed evidence, incomplete verification, unknown accounting, invoice allocation, callback idempotence, overhead allocation, conservative reservation, concurrent reservations, unknown settlement and breached bounds.

The LiteLLM contract tests use installed version 1.80.0's real CustomLogger and ModelResponse classes, verify all four hook signatures, call sync and async hooks, and dispatch an SDK mock completion into the registered callback. Ambient provider credentials are removed in the contract-test environment, and outbound socket connections are blocked during callback execution. Local loopback is allowed for Windows asyncio initialization. No provider request or real-provider claim is involved.

## Demonstration

From the repository directory:

```powershell
& ..\..\work\venv\Scripts\token-guard.exe --output demo-output
& ..\..\work\clean-venv\Scripts\token-guard.exe --output ..\wheel-demo
```

Both succeeded. Repeated fixture ingestion is idempotent. Synthetic baseline: USD 0.0129 total, 3/3 successes, USD 0.0043 per success. Synthetic candidate: USD 0.0102 total, 2/3 successes, USD 0.0051 per success, including a retry. Shadow records all have `action_taken=false` and counterfactual savings `null`. No historical or measured workload results are implied.

## Secret and claim inspection

```powershell
& ..\..\work\venv\Scripts\python.exe tools\audit.py
```

Source/docs/fixture heuristic scan: no findings. Archive content scan: no findings. Manual review checked the README, methodology, research status, licensing boundary and example report for unsupported commercial savings or historical research claims. No external dataset or source archive was imported. Heuristic scanning cannot guarantee the absence of every possible secret or misleading phrase; repeat review on any changed publication artifact.

## Research integrity and live testing

No protected holdout access. Gates 1 and 2 closed; protected look counter 8 unchanged. Historical integration pending. No paid calls; live testing remains blocked on verified credentials, current price and conservative experiment bounds. See research-status.md.

## Git and publication state

Initialized local branch `main`; no commits, remotes, push or external publication. The desktop sandbox created the directory with an Administrators ownership entry, causing Git's ownership warning in the unprivileged shell. Read-only Git checks succeeded with a **per-command**, exact-path `-c safe.directory=...` override; no global Git trust settings were changed. If the warning persists for the owner, use a new user-owned extraction of the source archive or correct the local directory ownership before normal Git work. This environment detail does not affect package installation or tests.

The release remains an engineering preview with the limitations documented in limitations.md. Owner copyright/name review, hosted CI and explicit publication approval remain outstanding.
