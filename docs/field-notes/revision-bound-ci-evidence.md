# Research note: A green CI run is not a savings receipt

December 24, 2026 · Public evidence note · No customer savings claim

A workflow can report that a job passed without proving that the result belongs to the revision under review. The distinction matters when a team uses prior test results to decide whether to pay for another AI run. A pass on an older revision is not a pass on the current revision.

## A check you can reproduce

Arthrun's public repository has two successful GitHub Actions runs that evaluated different revisions. Both show five successful jobs: the core suite on Python 3.11, 3.12, and 3.13, the LiteLLM contract job, and the SDK components job.

| Public record | Revision | Successful jobs |
| --- | --- | ---: |
| [Onboarding branch run](https://github.com/crazybalak43-create/arthrun/actions/runs/50985012008) | [`ee61e73`](https://github.com/crazybalak43-create/arthrun/commit/ee61e739de955ae0fe077179a7bd3e54a580c3c0) | 5/5 |
| [Main run after the merge](https://github.com/crazybalak43-create/arthrun/actions/runs/51281194960) | [`13ece18`](https://github.com/crazybalak43-create/arthrun/commit/13ece18a5224852466cd07aae3554099fdcf1eea) | 5/5 |

Open both run pages and compare their commits. The branch's green result is not a substitute for the main revision's own evidence. The main run provides software-test evidence for that revision, not business approval or proof that a provider charge was avoided.

## What a cost-saving test would need

Record the revision and test result available **before** the decision, not just the final status. Then compare the same work under the normal retry or escalation policy and the proposed policy. Use the same acceptance checks and deadlines. Count only attributable avoided charges, subtract the cost of checking and using the evidence, and report any lost verified outcomes.

The CI example supports the first step: identifying which revision passed. It does not measure a skipped paid retry, production savings, or an advantage over another product. This note does not add CI ingestion or automatic recovery to the public CLI. The public [review workflow](../review-workflow.md) covers comparing already-recorded attempts and outcomes.
