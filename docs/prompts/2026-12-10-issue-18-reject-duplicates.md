# Issue #18: reject identical progress without writing

## Reproducible request

> Apply a minimal fix for Issue #18: when progress content is identical, do not write to GitHub; reject the new operation and return a receipt. For identical content with distinct operation IDs, end the queue item without automatic retries or human action. Preserve same-operation idempotency, accepted-write timeout reconciliation, own-author isolation, ambiguity refusal, and stale-result protection. Do not expand the initial release's feature scope.

## Approach

- Executor: Codex on the current local workstation. Reuse assigned Issue #18; do not create a duplicate task.
- Fetch origin and compare main and the existing `fix/issue-18-truthful-op-evidence` branch. No open PR was returned. Start `fix/issue-18-reject-duplicate-progress` from `origin/main` at `747ce70`; preserve the old branch, whose PATCH-on-new-ID behavior differs from this request.
- Parse the existing own-author comment's metadata. For identical content with a different explicit operation ID, return `changed: false`, `outcome: "rejected_duplicate"`, the remote ID and the requested ID without a POST or PATCH. Keep same-operation and legacy no-ID no-ops.
- Add `rejected_duplicate` to the synchronization receipt status enum. Verify result bindings before reporting matched fields. Persist duplicate rejection as terminal, return it in the run summary, and skip it after restart. Retain the remote operation ID in the record note and do not claim it matches the rejected operation.
- Update the relevant contract, README, capability and usage documentation, English AI log and ignored Chinese local progress. Record the change in the local knowledge branch without publishing private knowledge.

## Validation and limits

Focused API and queue fixtures cover distinct IDs, missing remote IDs, unchanged remote bodies and write counts, same-operation no-ops, truthful evidence, terminal persistence, subsequent changed-content publication, and mismatched result refusal. Existing tests retain timeout reconciliation, author isolation, ambiguity and stale-result coverage. These checks do not prove live GitHub behavior, physical two-device behavior, exactly-once delivery, or multi-account permissions.

Compatibility: consumers must accept the new `rejected_duplicate` enum value. Rejection is returned to the caller and stored in the queue; no extra rejection comment is posted to GitHub. Existing stale/external-comment guards keep precedence. No PR merge, credential changes, local execution replay, provider calls, or remote knowledge publication is authorized by this repair.
