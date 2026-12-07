---
date: 2026-12-07
task: Fix simultaneous check-before-reservation race (#10) and isolate pip prefix-install staging (#14), re-verify in a single clean combined run, update docs/vault, push feat/two-plugin-completion, and comment on #10 and #14
status: completed
model: Gemini 4 Neon (High)
issue: "#10, #14"
commit: "2779cce..e19af7a (plus documentation commit)"
context_files:
  - docs/local-execution.md
  - docs/two-plugin-acceptance.md
  - docs/validation.md
---

# Reproducible Prompt

> Inspect the remaining acceptance re-review findings on GitHub Issues `#10` and `#14` (Issue
> `#12` closed): make duplicate/replay/uncertain-state validation and `execution_attempt`
> reservation one serialized local operation before launching any runner (#10), stage clean
> temporary package copies during prefix-install tests so `pip install` never collides with
> repository `build/` directories (`WinError 5` / `183`) (#14), add two-thread barrier regressions
> forcing simultaneous callers through the pre-reservation window, verify the entire `#9–#14`
> combined suite in one clean run, update documentation, local progress, and local knowledge vault,
> push `feat/two-plugin-completion`, and post follow-up comments on `#10` and `#14`.

## Key Actions

1. **Issue #10 (`2779cce`)**: Added per-store in-process `threading.Lock` serialization inside
   `workstation_lock()` (`packages/local-execution/agent_knowledge_local/locking.py`), added
   `@serialized` `ReceiptStore.reserve_attempt()` (`receipts.py`) executing orphan materialization,
   unresolved/active/replay checks, request persistence, `_ACTIVE_ATTEMPTS` registration, and
   `execution_attempt` insertion atomically inside one lock before runner launch (`executor.py`), and
   added `test_simultaneous_execute_calls_serialize_reservation_and_launch_once` with two-thread
   barriers for both identical `request_id` and same-Issue calls.
2. **Issue #14 (`e19af7a`)**: Added `_stage_package()` in `tests/test_local_execution.py` (in
   `2779cce`), `tests/test_github_collaboration.py`, and `tests/test_two_plugin_acceptance.py`
   copying package sources cleanly (excluding `build/`, `dist/`, `*.egg-info`, `__pycache__`) before
   running `pip install --prefix`, and added an end-to-end two-thread simultaneous-start barrier
   regression.

## Verified Outcomes

- Single clean default-environment combined run (`.venv\Scripts\python.exe -m pytest -q tests/test_shared_contracts.py tests/test_local_execution.py tests/test_github_collaboration.py tests/test_sync_coordinator.py tests/test_knowledge_branch.py tests/test_two_plugin_acceptance.py`): **38 passed, 2 subtests passed in 133.33s**, zero `packages/*/build` artifacts created.
- `.venv\Scripts\python.exe -m pytest -q tests/test_client_schema.py tests/test_github_tasks.py tests/test_github_ci.py tests/test_overlap.py tests/test_overlap_report.py tests/test_adapters.py`: **91 passed in 105.66s**.
- `npm.cmd test`: **5/5 passed (14.42s)**; `npm.cmd run test:package`: **1/1 passed (76.16s)**.
- Live physical two-device collaboration (same-account and independent-account GitHub evidence)
  and paid model executions remain explicitly unrun.
