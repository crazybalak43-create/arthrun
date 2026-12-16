# Source, dependency and data licensing review

Reviewed locally on 2026-12-06 for the integrated v0.1.0rc1 candidate.

## Original software

The core uses Python's standard library and has no runtime dependencies. Original project source, documentation and invented fixture use the root MIT license, with the root notice now "Copyright (c) 2026 Varun Danewa". No ownership identity was inferred from a Windows username. Contributor/rights-holder authority is an owner attestation, recorded as a final metadata item in docs/owner-review.md. AI assistance is disclosed in the README.

## Optional dependency

LiteLLM is imported, not vendored. The inspected installed 1.80.0 METADATA declares MIT; its actual LICENSE excludes enterprise/ content, if present, from that grant and refers to a separate license there. Only standard SDK CustomLogger/ModelResponse are used. No enterprise source or dependency artifact is redistributed. Its [pinned package metadata](https://pypi.org/project/litellm/1.80.0/) is the reference. dependency-inventory.json and constraints-litellm.txt record the tested optional environment, not a relicensing grant. Dependencies retain their own notices and terms.

## Integrated public research

The actual received LICENSE, PROVENANCE.md and redaction receipt were inspected after ZIP/internal-manifest verification. The original research source/audit code is MIT. All task observations are original synthetic examples; no restricted benchmark or historical dataset is included. Sanitized provider requests, responses and usage are research evidence, with a documented original/public hash distinction. Original IDs/fingerprints/provider timestamps, private logs and the full third-party price-page snapshot are not distributed. Factual applicable rates and a source URL/snapshot hash are included instead.

The preserved research license explicitly does not purport to relicense provider documentation, service names or third-party material. Retain its separate LICENSE and PROVENANCE.md, both in the integrated tree and unchanged original ZIP. The root MIT notice covers original project material and does not override that boundary.

[OpenAI Services Agreement section 4](https://openai.com/policies/services-agreement/) assigns OpenAI's output rights, if any, to the customer as between the parties, to the extent permitted by law, while leaving responsibility for input rights with the customer. The [individual-service terms](https://openai.com/policies/row-terms-of-use/) describe a similar output assignment; neither creates exclusivity over similar output or transfers unrelated third-party rights. These terms support the supplied package's stated first-party research use; this review cannot independently authenticate the originating account's contract or the owner's legal authority. No contrary source-data license or missing redistributed dependency notice was identified in the supplied files.

The [MIT conditions](https://opensource.org/license/mit) require preservation of the notice/permission text in copies or substantial portions. Those notices are included. No external publishing occurs as a result of this review. Any new imported data or vendored dependency needs a separate material-specific review.

Personal-launch update: Varun Danewa supplied his legal name and India jurisdiction. No company or registered rights are asserted. The root placeholder attribution and source metadata were updated; historical research notices remain verbatim. Existing completed binaries retain their historical notices and will not be relabeled or uploaded as this source-only launch.
# Selective engineering preview rc2

The optional pricing reproduction script fetches pinned LiteLLM and Langfuse source
into temporary local storage and verifies Git blob hashes before execution. It
does not redistribute these competitor source files. Their original copyright
and licensing remain applicable at their upstream repositories. Revisions,
component paths, adapters and exclusions are documented in
`docs/release-notes-v0.1.0rc2.md`. New Arthrun assurance modules and invented
fixtures retain this repository's MIT notice. Existing notices below remain intact.
