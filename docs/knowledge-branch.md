# Cross-device shared knowledge branch (`#13`)

> Current executable: [agent-collab](optional-tools.md). Legacy command examples below are historical and are not supported entry points. Retained data/algorithm policies still apply; use the current guide for invocation.

This document describes the optional indexed-knowledge utility. The [base Skill workflow](github-first.md) may instead read reviewed Markdown alongside code with `git show` at a fixed commit; no dedicated branch is required. Existing branches/data remain intact. Nested index-relative link resolution remains separately tracked in [#20](https://github.com/ZS912719/github-agent-collab/issues/20).

Cross-device shared team knowledge uses a dedicated Git branch in the same GitHub repository (alongside GitHub Issues for task assignment and Pull Requests for code delivery). Local SQLite/WAL files, mailboxes, credentials, and unreviewed local drafts are never synchronized through Git.

Authoritative contracts are defined in [the two-plugin architecture specification](two-plugin-architecture.md) and [Decision 0002](decisions/0002-two-plugin-architecture.md).

---

## 1. Branch naming, layout, and commit-pinned references

- **Configured branch convention**: `team-knowledge-vault` is the standard branch name convention (matching the repository's existing local knowledge-vault branch) and remains explicitly configurable via `--knowledge_branch` / `knowledge_branch` so workflows never hardcode or auto-create a remote branch.
- **Branch layout**:
  - `Context-Index.md`: top-level navigation index linking topic files with relative Markdown links.
  - `topics/*.md`: reviewed topic notes indexed by heading.
  - Optional `evidence/*.json` or supporting Markdown linked from `Context-Index.md`.
- **Immutable pinning (`knowledge-reference` `1.0`)**:
  - `ProgressService.get_knowledge_reference(knowledge_branch, ...)` resolves the branch commit SHA via process-free GitHub REST APIs (`github_api_process_free`) and computes `{path, sha256, byte_length}` for `Context-Index.md` and referenced topic documents.
  - `ProgressService.read_knowledge_document(knowledge_commit, path, expected_sha256=...)` strictly requires a 40-char lowercase commit SHA and verifies `sha256` integrity when provided.
  - `linked_task` binds `{issue_number, pr_number, source_commit}` to the exact `knowledge_commit`.

---

## 2. Explicit failure handling & non-fabrication

When the configured branch is missing, inaccessible, unreachable, rate-limited, or has moved past a `pinned_commit`, `get_knowledge_reference` applies consistent availability classification across all retrieval stages (branch commit, repository tree, `Context-Index.md` blob, and subsequent indexed document blobs). It returns a validated `knowledge-reference` (`1.0`) failure packet with a non-empty machine-readable `diagnostic_code`, discards any partial blob retrieval, and **never** fabricates an empty or partial `resolved` response:

| `availability_status` | `knowledge_commit` | `documents` | `diagnostic_code` |
| --- | --- | --- | --- |
| `branch_missing` | `null` | `null` | `github_branch_not_found` |
| `access_denied` | `null` | `null` | `github_access_denied` |
| `unavailable_offline` | `null` | `null` | `github_unavailable_offline` or `github_rate_limited` |
| `stale_reference` | Stale or pinned 40-char SHA | `null` | `knowledge_branch_advanced` or `missing_indexed_document` |

Genuine malformed-content validation errors (unsupported encoding, invalid base64, non-UTF-8 bytes, NUL bytes, size/path limits) and untranslated `GitHubError` codes after tree resolution (such as blob `not_found` or `http_error`) continue to raise explicitly instead of being masked as offline/access failures.

Dangling relative Markdown links inside `Context-Index.md` (referencing files absent from the resolved commit tree) surface explicitly as `availability_status: "stale_reference"` with `diagnostic_code: "missing_indexed_document"` instead of silently returning `resolved`.

---

## 3. Human-gated proposals & conflict policy

Updates to the shared knowledge branch follow `knowledge-proposal` (`1.0`):
- **Explicit human approval gate**: `requires_human_approval` MUST be `true`; unreviewed local drafts or `.local/` / `.sqlite` / `-wal` / `-shm` / `.env` paths are rejected by schema validation.
- **No silent branch creation, auto-merge, or force-push**: `initial_branch_proposal` defaults to `false`; `base_knowledge_commit` is required for updates.
- **Compare-and-swap conflict check**: `verify_proposal_against_remote` (and `ak-sync check-proposals` after an outage) compares `base_knowledge_commit` against the remote branch tip and surfaces `conflict_stale_revision` (`requires_human_action: true`) if the branch moved concurrently.
- **Coexistence with legacy local knowledge**: `service.py` / `knowledge.py` in `local-execution` remain local-only compatibility modes and are never implicitly uploaded to the remote knowledge branch.

---

## 4. Validation summary

### What this proves
- Simulated GitHub branch tests with process-call guards (`tests/test_knowledge_branch.py`, 8 tests / 21 subtests) confirm two isolated `ProgressService` instances without local Git or SQLite retrieve identical `knowledge_commit` SHA-256 document digests, detect digest tampering, surface `branch_missing`, `access_denied`, `unavailable_offline` (distinguishing `github_unavailable_offline` vs `github_rate_limited`), and `stale_reference` across branch, tree, index blob, and subsequent document blob stages without returning partial `resolved` packets, preserve exceptions for malformed content and untranslated post-tree `GitHubError`s, and enforce `knowledge-proposal` (`1.0`) approval and stale-conflict gates across offline queueing and reconnect.

### What this does NOT prove
- Mocked branch/API and fault-injection tests do not prove live remote branch creation, multi-account GitHub push/PR review permissions, global network reliability, live provider throttling, content accuracy, or real two-device retrieval against a hosted GitHub repository (tracked in [two-plugin acceptance](two-plugin-acceptance.md)).
