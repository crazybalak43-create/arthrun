# Provenance, privacy and publication boundary

The original experiment is TG-FRESH-P1-001. Its protocol was frozen at
2026-12-06T05:10:58.893689+00:00 before any model inference. The byte-preserved
frozen/freeze.json authenticates hashes relative to that pre-inference manifest;
it is an integrity record, not an independent timestamp authority or signature.
The synthetic dataset hash is
c7a722f8cf694f7a4ad9a19717a5438cad6647ab6b9212daeaa60ae4e663d646.

Original private records and the original price-document snapshot remain preserved
in the originating workspace. Public copies retain all request bodies, provider
usage fields, response choices, model/tier identities, pairing slots and timings.
Provider response IDs, backend fingerprints and provider timestamps were removed.
The redaction receipt records the original private log hash, public log hash and
field counts. No response/usage content was synthesized or altered. Public JSONL
was reserialized, so its file hash intentionally differs from the private raw log.
No credentials, authorization headers, account identifiers, user screenshots,
private chat history or historical datasets are included.

records/prices.json contains factual rates extracted from the actual official
price schedule checked before dispatch, plus the original snapshot's SHA-256 and
official URL. The full third-party documentation is retained privately and is not
redistributed: no license to that documentation is assumed. Offline accounting
reproduces the arithmetic from those preserved price facts. It cannot authenticate
the provider's historical pricing web page or verify an invoice. Rates: USD 0.40
uncached input, 0.10 cached input, 1.60 output per million tokens. The pinned model
is gpt-4.1-mini-2025-04-14. It was marked deprecated in the checked catalog; actual
recorded responses confirm it was callable during the run.

The source code was created for this experiment using only Python's standard
library. No code or data from tau2-bench or inaccessible historical archives is in
this asset. The original task generator and original verifier are preserved; the
new audit uses independent arithmetic and a separately written terminal oracle.
All synthetic task observations are original examples, not restricted benchmarks.

Original source/audit code is supplied under the included MIT license. This license
does not purport to license OpenAI documentation, service names or third-party
service output. Synthetic data and factual provider-usage records may be reused
as research evidence subject to applicable rights and provider terms. No claim of
exclusive ownership or new license over third-party material is made.

The public export was checked for credential patterns, PEM private keys, email
addresses, personal Windows paths, authorization values and known ambient
credential values. Review is heuristic and is not a universal absence guarantee.
No paid calls were made for the export. Do not execute the archived live runner.

This is an insertion-ready research directory for a public repository; packaging
does not publish externally. No GitHub push, release or external upload was made.
