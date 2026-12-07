---
date: 2026-12-07
task: Fix acceptance re-review findings for Issues #10, #12, and #14, re-verify under default and deep Windows TEMP/TMP environments, update docs/vault, push feat/two-plugin-completion, and comment on Issues #10, #12, and #14
status: completed
model: Gemini 4 Neon (High)
issue: "#10, #12, #14"
commit: "26c5409..5e810c7 (plus documentation commit)"
context_files:
  - docs/local-execution.md
  - docs/sync-coordinator.md
  - docs/two-plugin-acceptance.md
  - docs/validation.md
---

# Reproducible Prompt

> Inspect the latest acceptance re-review comments on GitHub Issues `#10`, `#12`, and `#14` and
> implement the required fixes: preserve actively running child executions during concurrent
> reconciliation, handoff export, and unrelated task startup while still materializing
> interrupted/dead-owner attempts (#10); replace coarse 1-second timestamp and random-UUID sorting
> in `sync-coordinator` with strictly monotonic queue sequences, ingestion-time superseding of older
> pending intents, and strict causal checks preventing `progress_intent` from overwriting confirmed
> `execution_receipt` (#12); and isolate `pip install` `TEMP`/`TMP`/`TMPDIR` inside short
> temporary build directories across Windows prefix-install tests plus add end-to-end acceptance
> regressions (#14). Re-verify all suites, update docs, ignored local progress, and local
> knowledge vault, push `feat/two-plugin-completion`, and post follow-up comments on `#10`, `#12`,
> and `#14`.

## Key Actions

1. **Issue #10 (`26c5409`)**: Added thread-safe in-process active-attempt registration
   (`_ACTIVE_ATTEMPTS`) with `try/finally` cleanup, persisted `owner_pid` /
   `owner_process_identity`, cross-platform `is_process_alive()` (checking Windows
   `GetExitCodeProcess == 259` and POSIX `/proc/<pid>/stat`), `active_attempts_for()` duplicate
   guard, and `is_attempt_live()` filtering in `_materialize_unfinished_attempts_unlocked()`. Added
   regressions with real `subprocess.Popen` children and cross-process owner termination.
2. **Issue #12 (`337bbf2`)**: Added monotonic integer `sequence` persistence (`sequence.json`) in
   `SyncQueueStore`, sequence-first `list_records()` sorting, sequence-bounded
   `supersede_pending_intents()` invoked during `ingest_handoff_dir()`, and strict causal ordering in
   `_is_known_earlier_confirmed()` forbidding `progress_intent` from overwriting confirmed
   `execution_receipt` and forbidding `<=` same-second ambiguity. Added deterministic dual-ID-order
   same-second regressions.
3. **Issue #14 (`5e810c7`)**: Updated `_short_temp_dir()` and isolated `pip install` `TEMP`/`TMP`/
   `TMPDIR` across `tests/test_local_execution.py`, `tests/test_github_collaboration.py`, and
   `tests/test_two_plugin_acceptance.py`, and added end-to-end acceptance regressions for #10/#12.

## Verified Outcomes

- `.venv\Scripts\python.exe -m pytest -q tests/test_shared_contracts.py tests/test_local_execution.py tests/test_github_collaboration.py tests/test_sync_coordinator.py tests/test_knowledge_branch.py tests/test_two_plugin_acceptance.py`: **37 passed, 2 subtests passed in 106.16s**.
- Simulated deep (>120-char) Windows `TEMP`/`TMP` verification on the 3 prefix-install tests: **3 passed in 84.52s**.
- `.venv\Scripts\python.exe -m pytest -q tests/test_client_schema.py tests/test_github_tasks.py tests/test_github_ci.py tests/test_overlap.py tests/test_overlap_report.py tests/test_adapters.py`: **91 passed in 91.31s**.
- `npm.cmd test`: **5/5 passed (11.55s)**; `npm.cmd run test:package`: **1/1 passed (60.52s)**.
- Real two-device runs across separate physical hosts and live LLM provider runs remain unrun.
