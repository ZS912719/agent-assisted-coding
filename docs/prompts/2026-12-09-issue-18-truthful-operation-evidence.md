---
date: 2026-12-09
task: Preserve truthful operation_id evidence for identical progress payloads (Issue #18)
status: completed
model: Gemini 4 Neon (High)
issue: "#18"
commit: 3931beab2956f63f7f6b83319cc8715b05a420eb
context_files:
  - packages/github-collaboration/agent_knowledge_github/tools.py
  - packages/sync-coordinator/agent_knowledge_sync/coordinator.py
  - tests/test_github_collaboration.py
  - tests/test_sync_coordinator.py
  - docs/github-collaboration.md
  - docs/sync-coordinator.md
---

# Prompt Record: Issue #18 Truthful Operation Evidence

## Reproducible Prompt

> Fix GitHub Issue #18 (`fix(sync): preserve truthful operation evidence for identical progress payloads`) on a new branch `fix/issue-18-truthful-op-evidence` without modifying `packages/shared-contracts/` or relaxing any safety invariants. When `CollaborationTools.report_progress()` encounters an existing own-author progress comment with an identical `content-sha256` digest:
> 1. Return a zero-write no-op (`changed=False`) only when `operation_id` is `None` or already matches the remote comment's `operation_id`, and always report the actual remote `operation_id` (not an unstored caller ID).
> 2. When the caller supplies a distinct non-`None` `operation_id`, execute `PATCH` so the remote comment genuinely stores the new `<!-- operation-id:... -->` marker, and verify returned response metadata via `parse_progress_comment()`.
> 3. In `SyncCoordinator._attempt_publish()`, verify the returned `operation_id`, `digest`, and `issue` from `report_progress()` before populating `matched_fields` and confirming `confirmed_remote`; on any mismatch, park as `ambiguous_remote` (`requires_human_action=True`) without claiming `operation_id` matched.
> 4. Preserve `_is_known_earlier_confirmed()` external-comment conflict protection, timeout reconciliation, own-author isolation, and ambiguity refusal.
> 5. Add offline fake-API regressions with remote read-back assertions, update documentation, record prompt history, update ignored `LOCAL_PROGRESS.md` and local `team-knowledge-vault`, and leave branches unpushed.

## Key Actions

1. Tightened `CollaborationTools.report_progress()` in `packages/github-collaboration/agent_knowledge_github/tools.py` (`ce7df93bed442e8fc42393035e64f8a7be31e144`) to parse existing comments via `parse_progress_comment()`, return the remote `operation_id` on true no-ops, `PATCH` when an explicit distinct `operation_id` is provided, and read back returned `body` markers on `POST`/`PATCH`.
2. Updated `SyncCoordinator._attempt_publish()` in `packages/sync-coordinator/agent_knowledge_sync/coordinator.py` (`3931beab2956f63f7f6b83319cc8715b05a420eb`) to validate `operation_id`, `digest`, and `issue` from `report_progress()` before recording `matched_fields` and `confirmed_remote`, falling back to `ambiguous_remote` on any discrepancy.
3. Added offline fake-API regression tests in `tests/test_github_collaboration.py` and `tests/test_sync_coordinator.py` covering `op-A -> op-B` identical-payload `PATCH` refresh, `operation_id=None` read-back accuracy, timeout reconciliation, external comment `conflict_stale_revision`, and defensive `matched_fields` mismatch protection.
4. Updated `docs/github-collaboration.md`, `docs/sync-coordinator.md`, `docs/implementation-prompts.md`, ignored `LOCAL_PROGRESS.md`, and local `team-knowledge-vault`.

## Verified Outcomes

- Offline regression suite (`tests/test_shared_contracts.py`, `tests/test_github_collaboration.py`, `tests/test_sync_coordinator.py`, `tests/test_github_tasks.py`, `tests/test_knowledge_branch.py`): **38 passed, 2 subtests passed** (including AST isolation checks and standalone `--prefix` install with `git` stripped from `PATH`).
- What this proves: fake-API receipt `remote_evidence` and remote comment read-back match the confirmed `operation_id`, and existing conflict/timeout/isolation guards remain intact.
- What this does NOT prove: live GitHub API behavior, physical two-device concurrency, cross-account permission isolation, or distributed exactly-once delivery.
