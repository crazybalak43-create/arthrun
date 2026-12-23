# Developer onboarding preview (local candidate)

Base: public rc2, commit a661668864f50bf91ef86bb8ecc203821926c9e1.
This candidate is not published. The local version is 0.1.0rc2+onboarding.1.

- `arthrun quickstart` creates a fresh three-file invented evidence folder
  and runs a self-contained assessment from an installed wheel. Refuses existing
  paths.
- `arthrun review --folder PATH` reports the existing native economic
  assessment in text, including decision, next action, cost intervals and
  reconciliation issues. `--json` preserves assessment detail, adding a
  starter example flag. Existing assess exit codes and JSON are preserved.
- Added an installed-entry-point check, five focused tests and input guidance.
- No new runtime dependencies, inference, routing, private optimizer code, or
  claim of realized bill savings. Atomic budget/capture is not part of this
  candidate; it requires the original qualified implementation and separate
  review.
