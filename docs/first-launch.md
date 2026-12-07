# Free first-time GitHub launch

**Account update:** the user is now signed in, with dashboard username **crazybalak43-create**. The signup instructions below are retained for reference, not an outstanding request. Browser login does not establish a GitHub connector authorization. No account rename or publication has been performed.

## 1. Personal account — Varun performs authentication

Open [github.com/signup](https://github.com/signup). Request username **VARUN-DANEWA**; only the live signup form can confirm whether GitHub will accept it. Use an email account you control and create your password/passkey privately. Complete GitHub's CAPTCHA, email verification and any identity checks yourself. Choose **GitHub Free**, decline paid trials/upgrades, and do not add a payment method. Do not create an organization or buy a domain. Send only the confirmed public username when finished.

The [GitHub account guide](https://docs.github.com/en/account-and-profile/how-tos/account-management/creating-an-account-on-github) describes personal signup and email verification; [GitHub Free](https://docs.github.com/en/get-started/learning-about-github/githubs-plans) supports public repositories. There is no company-registration prerequisite for a personal account. Security/privacy settings and 2FA are owner-controlled: follow GitHub's guidance yourself and retain recovery codes privately. For public commits, use your actual GitHub-provided noreply address if you choose email privacy; do not invent the numeric account ID.

## 2. Professional profile

Draft display name: **Varun Danewa**. Draft location: **India**. Company: leave blank. Bio draft:

> Building reproducible AI workflow evaluations: verified-task economics, audit trails and developer tooling. Open to remote AI infrastructure roles.

Use the profile README supplied in the launch packet after reviewing it. GitHub shows a profile README from a public repository whose name exactly matches the account username. Account creation does not automatically publish that README. We'll use the confirmed username and ask for approval of the concrete public profile/repository content before publishing it.

Lead with executable work, test evidence and scoped findings. Pin the project once public. Do not claim employers, years of experience, degrees, production customers, paid savings or a TG-specific moat that the evidence does not establish. Do not put the salary target in the public bio. A personal photo is optional; a paid logo/domain is unnecessary.

## 3. Authorize an automation connection

After the account is verified, connect the available GitHub integration in Codex and complete its OAuth consent yourself. Connection is not currently confirmed. It can support later repository and CI work; grant only the intended scope. Never paste a token into chat. If the connection cannot perform a required action, use the official GitHub CLI with user-controlled browser/device login; no token should be embedded in scripts. Nothing is pushed during connection setup.

## 4. Review before public creation

Target after account confirmation: `<confirmed-user>/arthrun`. Title: Arthrun. Research codename: Token Guard. Current candidate version: **v0.1.0rc1 prerelease**. Review README, LICENSE, profile copy, repository description and release notes. Then explicitly approve the target owner/name and these public contents. No remote is created or pushed before that approval.

## 5. Publish source, run CI, create the first release

The first release is **source-only**. No completed software is rebuilt. Do not upload older Token Guard wheels as newly attributed/named binaries. After approval, initialize/commit the reviewed source, create the personal public repository and push main. Run the configured standard GitHub-hosted public Linux CI; do not select larger runners, Codespaces, private-repository overages or paid extras. The current workflow has no artifact-upload/cache-storage step. [GitHub's billing documentation](https://docs.github.com/en/billing/concepts/product-billing/github-actions) distinguishes free standard public runners from paid larger runners/storage.

Verify CI belongs to the exact pushed commit and is successful. Then create the annotated v0.1.0rc1 tag on that commit, push only that tag and publish the GitHub prerelease using the prepared release notes. GitHub supplies source ZIP/tar archives. The original research ZIP may be attached unchanged if included in the approved release assets. No PyPI account/upload is needed for this first launch. Record actual URLs and verify the downloadable source's research hashes.

The detailed remote procedure is in publication.md. Identity verification and publication consent remain owner steps. No paid call, live experiment, registration, trademark filing or domain purchase is part of this launch.
