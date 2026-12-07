---
date: 2026-12-07
task: Fix acceptance-review blocking findings for Issues #10, #12, #13, and #14, document, post Issue comments, and push feat/two-plugin-completion
status: completed
model: Gemini 4 Neon (High)
issue: "#10, #12, #13, #14"
commit: "7411ef3..e4d8b7b (plus documentation commit)"
context_files:
  - docs/local-execution.md
  - docs/sync-coordinator.md
  - docs/knowledge-branch.md
  - docs/two-plugin-acceptance.md
  - docs/validation.md
---

# Reproducible Prompt

> Proceed with the recommended fixes for the acceptance-review findings on Issues #10, #12, #13,
> and #14: materialize unfinished `execution_attempt` records to block replay and surface them for
> human reconciliation (#10), enforce target repository matching, pre-publish own-author conflict
> detection, and `reconciling` backoff/retry bounds (#12), surface dangling `Context-Index.md`
> links as `stale_reference` / `missing_indexed_document` instead of `resolved` (#13), add short-temp
> prefix guards and end-to-end regressions (#14), update documentation, local progress, local vault,
> and Issue #10/#12/#13/#14 comments, then commit and push `feat/two-plugin-completion`.

## Key Actions

1. **Issue #10 (`7411ef3`)**: Stored `task_ref`, `executor`, and `knowledge_ref_used` in
   `execution_attempt`; added `ReceiptStore.materialize_unfinished_attempts()` (called by
   `LocalExecutor.execute()`, `ReconcileService`, and `export_handoff()`) to materialize any
   interrupted `prepared`/`launched` attempt into `uncertain_execution` and block replay; marked
   attempts `finalized` inside `record_receipt()`. Added `KeyboardInterrupt` + hard-kill tests.
2. **Issue #12 (`a522d67`)**: Enforced `intended_target.repository` matching before publish,
   reconciliation, and proposal checking; added pre-publish `inspect_remote_progress()` conflict
   detection refusing overwrites of newer/external own-author comments while allowing ordered
   same-queue progression; enforced `next_retry_at` backoff and `max_attempts` escalation on
   `reconciling` reads. Added 3 regression tests.
3. **Issue #13 (`6076c8d`)**: Updated `fetch_knowledge_reference()` to emit
   `availability_status: "stale_reference"` with `diagnostic_code: "missing_indexed_document"` when
   `Context-Index.md` references files missing from the commit tree. Added dangling-link test.
4. **Issue #14 (`e4d8b7b`)**: Added Windows short-temp prefix helpers and end-to-end acceptance
   regressions covering all review findings.

## Verified Outcomes

- `.venv\Scripts\python.exe -m pytest -q tests/test_shared_contracts.py tests/test_local_execution.py tests/test_github_collaboration.py tests/test_sync_coordinator.py tests/test_knowledge_branch.py tests/test_two_plugin_acceptance.py`: **34 passed in 75.36s**.
- `.venv\Scripts\python.exe -m pytest -q tests/test_client_schema.py tests/test_github_tasks.py tests/test_github_ci.py tests/test_overlap.py tests/test_overlap_report.py tests/test_adapters.py`: **91 passed in 65.26s**.
- `npm.cmd test`: **5/5 passed**; `npm.cmd run test:package`: **1/1 passed**.
- Real live two-device runs across separate physical machines and paid LLM calls remain unrun.
