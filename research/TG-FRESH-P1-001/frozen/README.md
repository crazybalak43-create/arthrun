# Run the frozen pilot locally in PowerShell

Requires Python 3.10 or later and HTTPS access to api.openai.com and
developers.openai.com. No pip packages are required. A billed OpenAI Platform
project API key must have access to the pinned model and Chat Completions endpoint.
ChatGPT/Codex login alone is not that credential. Do not use a Codex session token.

Extract this complete folder to a local directory, then in the SAME PowerShell
window where you configured OPENAI_API_KEY, enter that folder. For example:

```powershell
Set-Location "$HOME\Downloads\tg_priority1"
python --version
python run.py --dry-run
python run.py
python summarize.py
```

Use your actual extraction path if different. If Windows provides Python as `py`,
replace `python` with `py` in these commands. Once a live run starts, do not repeat
it, delete live_run, or use another copy. If it stops, preserve the error and all
artifacts for reconciliation. No authorization headers or credentials are saved.

If you have not set the key yet, use this hidden prompt first, with PowerShell
transcription/logging disabled:

```powershell
$secureKey = Read-Host "OpenAI API key" -AsSecureString
$env:OPENAI_API_KEY = [System.Net.NetworkCredential]::new("", $secureKey).Password
Remove-Variable secureKey
```

The script reads the environment variable directly. No Codex config.toml or Codex
login changes are needed. If invoking through local Codex, start Codex from this
same PowerShell process so its commands inherit the variable, and ask it to run
these exact scripts once without modifying frozen files. The experiment's API cap
covers the experiment scripts, not separate billed Codex assistant interactions.

The frozen source files are hashed by run.py before dispatch. Official prices and
authenticated pinned-model access are checked again. Maximum reserved model API
cost for all arms together: $0.098304. The pinned model is deprecated; a 404 or
other access failure must stop this protocol, not trigger an improvised fallback.

Afterward, share live_run/summary.json, live_run/status.json, budget.jsonl and
provider_responses.jsonl for review; these contain synthetic task data and usage,
not the key. Remove the environment variable when finished:

```powershell
Remove-Item Env:OPENAI_API_KEY
```

PROTOCOL.md describes frozen assumptions, exact quality requirements and limits.
Nothing in the offline checks is a measured live model outcome.
