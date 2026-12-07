# First personal publication procedure — source only

Owner approval recorded on 2026-12-06: publish the prepared public `crazybalak43-create/arthrun` source repository and create the source-only `v0.1.0rc1` prerelease only after CI passes. GitHub CLI device login was selected. The steps below document that approved scope; they do not imply that remote creation or CI has already succeeded.

## Reviewable public metadata

- Title: Arthrun.
- Personal repository: `crazybalak43-create/arthrun`.
- Description: Reproducible economic evaluation of AI workflows: request ledgers, matched-policy comparisons, verified-task costs, and a frozen live minimization research record.
- Root MIT notice: Copyright (c) 2026 Varun Danewa.
- Historical research codename: Token Guard; frozen notices/evidence unchanged.
- First official release: v0.1.0rc1, marked prerelease, source-only.

Existing wheels/source build artifacts are preserved historical outputs, not rebuilt or uploaded as new-name packages. There is no PyPI publication, paid plan, domain purchase or organization setup in this procedure.

## After explicit approval — authenticated connector or CLI

Use the connected GitHub integration where its capabilities suffice. If CLI is required, install the official free GitHub CLI without buying a plan and complete `gh auth login` yourself. Do not paste/store tokens. The following PowerShell 7.4+ commands are prepared instructions, not an already executed publication:

```powershell
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true
$Owner = Read-Host 'Confirmed and approved personal GitHub username'
$TargetRepo = "$Owner/arthrun"
gh auth status
git init -b main
git config user.name 'Varun Danewa'
$CommitEmail = Read-Host 'Your actual GitHub-provided noreply or approved commit email'
git config user.email $CommitEmail
git add -- .
git -c core.whitespace=blank-at-eol,blank-at-eof,space-before-tab,cr-at-eol diff --cached --check
git diff --cached --stat
```

Review the exact staged files, secret scan and research byte-preservation receipt. Do not add environments, databases, credentials or private logs. The per-command whitespace setting recognizes archived CSV CRLF without altering its bytes. If an existing Git repository already contains the approved source, inspect it rather than reinitialize or reset its history. Stop on an existing remote/name or unexpected changes; never force push.

Once staged contents and the confirmed target are approved:

```powershell
git commit -m 'Launch Arthrun with preserved Token Guard research'
$ReleaseCommit = git rev-parse HEAD
$Description = (Get-Content docs/github-metadata.json -Raw | ConvertFrom-Json).description
gh repo create $TargetRepo --public --source . --remote origin --description $Description
git push -u origin main
gh repo edit $TargetRepo --default-branch main --add-topic ai-infrastructure --add-topic llm-evaluation --add-topic finops --add-topic litellm --add-topic reproducible-research
gh run list --repo $TargetRepo --workflow tests --commit $ReleaseCommit --json databaseId,headSha,status,conclusion,url
```

Wait for the workflow run for the exact commit. Use its returned databaseId:

```powershell
$RunId = Read-Host 'Workflow databaseId for the exact release commit'
gh run watch $RunId --repo $TargetRepo --exit-status
gh run view $RunId --repo $TargetRepo --json headSha,conclusion,url
```

Confirm headSha equals $ReleaseCommit and conclusion is success for every core/research matrix and optional SDK job. On failure, stop before tagging; review any fix separately. Hosted CI is not claimed as already passing. Use only standard public runners; do not enable paid upgrades or add a payment method.

After that exact commit passes and release approval still applies:

```powershell
git tag -a v0.1.0rc1 $ReleaseCommit -m 'Arthrun v0.1.0rc1 engineering preview'
git push origin refs/tags/v0.1.0rc1
gh release create v0.1.0rc1 research/packages/token_guard_public_research_asset.zip --repo $TargetRepo --verify-tag --prerelease --title 'Arthrun v0.1.0rc1' --notes-file docs/release-notes-v0.1.0rc1.md
gh release view v0.1.0rc1 --repo $TargetRepo --json url,tagName,isPrerelease,assets
```

GitHub generates the source archives; no binary rebuild is requested. Verify the tag/commit, source download, research ZIP SHA256 and release's prerelease flag. Stop if a tag or release exists; do not replace it automatically. Record public URLs only after observed success. Profile README publication is a separate reviewed public action under the same personal account, not evidence of company incorporation.

References: [account creation](https://docs.github.com/en/account-and-profile/how-tos/account-management/creating-an-account-on-github), [gh repo create](https://cli.github.com/manual/gh_repo_create), [gh release create](https://cli.github.com/manual/gh_release_create). No remote command in this document has been executed.
