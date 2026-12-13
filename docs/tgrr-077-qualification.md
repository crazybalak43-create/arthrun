# TGRR-077 integration qualification

Date: 2026-12-13. Scope: public engineering-preview source integration, not a
production-certified Langfuse connector, paid service, or economic validation.
Existing package version remains 0.1.0rc1; this source change does not replace an
existing GitHub release/tag or publish a package to PyPI.

## Implemented

Integrated the recovered offline bridge into `token_guard.langfuse` with the
installed `arthrun-import-langfuse` command. Added manifest-driven local loading,
JSONL/gzip and repeated-window inputs, transferred-size/row-count/project checks,
source hashes, sibling-generation aggregation with overhead once per attempt,
hierarchy and timestamp checks, contradictory-cost rejection, controlled malformed
input errors, and automatic existing-readiness reporting. Added documented examples,
independent conventional SQL parity checking, regression cases and CI coverage.

The original downloaded prototype remains a separate unmodified local artifact.
Source ZIP SHA-256: `0efc23d9aebf61cdb90540a3b536d1adeff8632810aeffdac2908b6528365fd3`.
Its 15 original tests were independently executed against the existing package and
passed before integration. The copied original test suite now exercises package
imports and the expanded sibling-generation behavior rather than rejecting every
multi-generation trace.

Preserved the existing local readiness safeguard requiring consistent comparison
labels across policies and retries; its six regression cases remain included.
No ledger, budget, evaluation or historical research mechanism was replaced.

## Executed qualification

- CPython 3.12.14 with historical LiteLLM 1.80.0 optional mock contracts: 152 tests
  passed. Mock SDK dispatch does not perform inference.
- CPython 3.13: 152 discovered, 140 passed and 12 optional SDK tests skipped.
- Clean installed wheel: core suite and command execution checked without source
  package imports. The readiness example correctly blocks the synthetic quality
  regression. Source distribution and wheel build offline without new dependencies.
- Original frozen public research: all 32 archive files and manifest verified;
  eight original integrity tests pass; frozen and integrated source bytes unchanged.
- Conventional SQLite aggregation exactly matches both policies' expenditure,
  attempt counts, verified successes and unit costs on the invented fixture.
- Source/docs/fixture credential-and-claims scan returned no findings. This is a
  scoped heuristic, not proof that every possible secret or unsupported statement
  is absent. Reviewed publication inventory contains public source and invented
  fixtures, not private checkpoints or environments.

Commands from repository root, using the relevant installed Python environment:

```sh
python -m unittest discover -s tests -v
python tools/check_research.py
python tools/qualify_langfuse.py
python tools/audit.py
arthrun-import-langfuse --observations examples/langfuse/observations.jsonl --scores examples/langfuse/scores.jsonl --mapping examples/langfuse/mapping.json --out new-bundle.json
token-guard --readiness new-bundle.json
```

The last command must exit 2 on this fixture, with `quality_outcomes_differ` and
`task_quality_mismatch`; that is expected protective behavior. Hosted CI results
must be checked against the exact published commit rather than inferred from
these local runs. CI now runs the importer example and conventional SQL check.

## Decision and limits

The implementation qualifies as a narrow public engineering-preview feature:
offline installation and commands work; failure modes and quality safeguards are
tested; public research bytes are preserved; supported official schema fields and
file formats are identified; and limitations are explicit. This does not qualify
it as field-tested, comprehensive, independently certified or commercially proven.

See [the importer contract](langfuse.md) for rejected schemas and allocations.
Manifest authenticity, omitted attempts, runtime hashes and external-review
attestations cannot be independently established by this importer. Manual mapping,
in-memory ingestion, strict score semantics, unknown zero costs and conflicting
updates remain constraints. No genuine customer export was available in the
authorized input. No paid access was obtained to fill that gap.

Against an informed SQL/Python alternative, arithmetic parity is demonstrated;
setup-time advantage, differentiation and willingness to pay are not. The useful
deliverable is reusable import/validation/readiness engineering and a reproducible
portfolio example. Startup viability and premium-job outcomes remain unresolved.
Independent fully loaded savings at externally verified equal quality remain
unproven. No new inference, paid-provider expenditure or protected-data access;
protected gates remain closed and the look counter remains eight.
