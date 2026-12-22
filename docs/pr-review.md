# Review AI workflow costs in a pull request

The CLI reads local evaluation records. It cannot infer the cost of a code diff.
The bundled example is synthetic. A run summary is visible in GitHub Actions.
It does not post a comment or decide whether a PR merges.

## Trusted CI step

Use this step inside an existing trusted Linux job with the reviewed wheel installed,
input files prepared, and a trusted evaluation directory. Set ARTHRUN_INPUT to
that directory. Keep credentials, raw traces and untrusted PR code out of the
reporting job. Scope repository access to read-only where needed. Use your own
pinned, trusted workflow and independent rate policy. Do not evaluate a contract
edited by the candidate as if it were independent evidence.

```yaml
- name: Check AI workflow costs
  id: economics
  shell: bash
  env:
    ARTHRUN_INPUT: /trusted/evaluation
  run: |
    set -eu
    out=$(mktemp -d)
    p="$ARTHRUN_INPUT"
    rc=0
    arthrun assess --gateway "$p/gateway.jsonl" --observations "$p/observations.jsonl" \
      --contract "$p/run.json" --pricing "$p/pricing.json" \
      --summary "$out/review.md" > "$out/result.json" || rc=$?
    echo "assessment_exit=$rc" >> "$GITHUB_OUTPUT"
    test -s "$out/review.md" || exit 2
    cat "$out/review.md" >> "$GITHUB_STEP_SUMMARY"
    exit "$rc"
```

The step preserves the economic exit and can fail the job. Keep it outside required
checks while evaluating usefulness. If you make the step advisory using your own
workflow policy, keep the raw exit and inspect the status before making decisions.
Always use a fresh temporary directory. GitHub supplies an existing summary file,
so append the generated report there instead of passing that path to --summary.
Keep JSON private. It can contain identifiers. Decide whether aggregate costs and
input digest prefixes may be shared with everyone able to read your workflow logs.

## How to decide

| Exit | Status or observation | Action |
|---|---|---|
| 0 | conditional_pass | The minimum is inclusive. Confirm provenance before relying on it. |
| 3 | conditional_fail | A negative upper savings bound means a cost increase. A nonnegative lower bound means insufficient savings. Otherwise cost direction remains unresolved. |
| 3 | uncertain | The supported range straddles the savings target. Narrow the rate bounds. |
| 3 | quality_blocked | Task outcomes changed. Check lost and newly passing tasks, even if totals match. |
| 3 | quality_floor_blocked or baseline_lower_zero | Do not claim savings. Review the success floor or baseline. |
| 2 | invalid_evidence or reconciliation_blocked | Fix malformed, unsupported, missing, extra or mismatched records. |
| 2 or 3 | Summary failure on stderr | Discard the report. JSON remains the assessment. A write failure converts an otherwise successful process to 2 and preserves existing nonzero assessment codes. |

Argument errors can exit 2 before producing any files. Require a completed command
and a new report. Never reuse an old Markdown file. Markdown is capped at 8 KiB.
It omits free-form source text and labels. Costs are exact decimal USD.
The paired interval accounts for shared rates. Do not subtract independent endpoints.
The breakdown aggregates changes within shared tariffs and shows changes in supplied
overhead. It explains accounting differences, not the causal effect of a code change.

## Inputs and repeated runs

1. **Platform owner** supplies one gateway row and one observation per physical
   attempt, including failed retries. Bind independent request IDs, project,
   models, trace IDs and aliases. Match the evaluated base and head revisions
   to the actual PR using your job's trusted artifact metadata.
2. **Evaluation owner** supplies matched tasks, input digests, verifier and label
   versions, ordered attempts with terminal outcomes, scope and quality floor.
   Recalculate overhead for verification, human work, tools and infrastructure.
   Do not replace missing amounts with zero. Only use explicit zero for known
   absence. Missing required overhead blocks assessment.
3. **Cost owner** reviews [pricing.json](../examples/assurance/pricing.json).
   It holds gateway prices, observation prices, usage-key mapping, tariff bindings
   and ranges. Keep this version outside the candidate's control. Recheck it on
   model, revision, account, contract or export changes. No automatic rate updates.
4. Prepare [run.json](../examples/assurance/run.json) for each comparison. The
   CLI rejects conflicting full and split contracts. It records both files'
   SHA-256 digests. Fingerprints help identify inputs but cannot prove timestamps,
   provenance or whether the comparison is fresh.
5. For existing instrumented jobs, [capture](durable-capture.md) can assemble the
   inventory and evidence from the sealed registration journal and exact correlation
   keys in both logs. Use a new journal per scope. Provide --expected-seal from a
   separate trusted record. Capture uses its own frozen template, with no --pricing
   override. Every real send still needs a registered begin and finish.

Only the documented [flat text subset](expenditure-assurance.md) is supported.
Response-cache hits, arbitrary export schemas, tiered pricing, multimodal charges,
credits, taxes and hidden retries are outside this comparison. Explicit separate
overhead is distinct from provider tool charges. Some incompatible inputs are
rejected, while omitted activity across every source may be undetectable. A
callback alone cannot prove physical completeness. Do not approve a change
if coverage or price authority is unresolved.
