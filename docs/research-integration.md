# TG-FRESH-P1-001 integration receipt

Integration completed locally on 2026-12-06. The received public archive matched the expected SHA256 `6d9b31a545915b97da5bd4b09435202843dbcd9b12bc80929de11aecd17eb5f0` (44,704 bytes, 32 distributed files). Every internal SHA256SUMS entry verified before copying. The original archive is preserved unchanged at `research/packages/token_guard_public_research_asset.zip`, including its original wrapper README, INTEGRATION.md, license/provenance and full export manifest.

The original package's INTEGRATION.md was read as package documentation, within the user's explicit request to integrate and verify. It did not authorize publication, additional paid calls or changes to frozen source. Its research/ tree was copied into the repository without byte changes or replacement of production modules. The complete copied tree is checked against the preserved ZIP before and after offline verification.

## Verification

From repository root:

```sh
python tools/verify_research_package.py research/packages/token_guard_public_research_asset.zip
python tools/check_research.py
```

The second command copies the evidence to a temporary directory, executes only the original audit.py and the original eight test_audit.py tests with outbound socket calls blocked, and verifies the repository evidence again afterwards. All eight passed. The audit reproduced total usage-derived API expenditure USD 0.0042504, raw-to-minimized reduction 24.693396226415...%, zero incremental TG API advantage, and 24 correct arm-checkpoint results. Frozen source, protocol, original verifiers, provider usage, price facts, budget logs, redaction receipt and original results remain unchanged. No live runner was executed.

The task manifest contains four distinct IDs: fresh-1, fresh-2, fresh-3 and fresh-4. Each has two rounds. These are four trajectory identities and eight checkpoints per arm, not eight independent tasks. Distinct identifiers do not establish statistical independence. The classification remains successful live minimization demonstration, insufficiently informative TG-specific differentiation test.

## Evidence and licensing boundaries

Provider usage is measured; dollar expenditure is reconstructed from preserved applicable price facts. Invoice settlement is not verified. The all-in economics engine is deliberately not fed invented overhead values or a misleading mapping of retrieval turns to retries. Any future schema adapter belongs outside immutable evidence and needs its own review.

The original public redaction receipt intentionally distinguishes the sanitized provider-log hash from the private original log. Private records, full provider documentation and historical archives were not imported. The original research LICENSE and PROVENANCE.md are retained verbatim; no license over third-party material is implied by the project MIT notice.

Git attributes disable text conversion for research/**, preventing checkout line-ending conversion from breaking frozen hashes. The source distribution and repository contain the evidence and preserved ZIP; the core wheel contains the library and invented fixture. CI now invokes the safe research checker; hosted results remain unexecuted until an approved push.
