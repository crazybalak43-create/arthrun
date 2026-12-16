# Experimental durable execution capture

`token_guard.attempt_capture.AttemptCapture` records a physical attempt before
dispatch, separately from completion. It has no private optimization dependency
and does not choose a rollout portfolio. `arthrun capture --help` documents create,
begin, finish, status, seal and assess operations.

Freeze a reviewed task/policy template and correlation binding with `create`.
Each `begin` commits a unique physical correlation ID and logical retry slot before
returning. A duplicate begin never authorizes another send. `finish` accepts an
identical repeated completion, rejects conflicting provider request identities,
and requires a resolved nonterminal predecessor before the next retry. A crash
after registration retains an unresolved attempt. There is no automatic release,
resend or deletion.

`seal` requires every frozen task/policy pair to have a complete terminal sequence
and every registered attempt to have completion evidence. Retain its digest
independently. `captured_assessment(gateway, observations, capture,
expected_seal=retained_digest)` validates the sealed snapshot, joins both native
streams using an exact attempt-specific correlation, then runs basic tariff
assessment. Missing rows in either or both sources block assessment.

The caller must register every physical send, propagate its opaque ID to both
systems, and disable or intercept internal SDK retries/fallbacks. Trace IDs and
logical request IDs are not substitutes. Caller-supplied IDs must be unique; the
API checks uniqueness rather than generating remote request IDs. Source identity,
quality, bounds, registration chronology and storage remain trusted externally.
An attempt absent from capture and both sources is undetectable. An external seal
is a commitment, not authentication or proof of historical timing. Trusted local
SQLite storage on one host only; no exactly-once remote execution guarantee.

Qualification includes local process hard exits, eight-process same-slot races,
restart, duplicate/conflicting records, missing native rows and postseal edits.
The optional component probe exercises real LiteLLM SDK HTTP sends and Langfuse
SDK OTLP transport against loopback mocks. It does not qualify a deployed gateway,
a running Langfuse server, its export pipeline or arbitrary retries. No production
dispatch wrapper or atomic cross-ledger budget/capture integration is claimed.
