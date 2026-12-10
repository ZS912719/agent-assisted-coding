---
date: 2026-12-10
task: Preserve structured availability results during blob download failures in fetch_knowledge_reference
status: completed
model: Gemini 4 Neon (High)
issue: "#21"
commit: 0804cbed25401823617a109f02242752fb3c3409
context_files:
  - packages/github-collaboration/agent_knowledge_github/knowledge.py
  - tests/test_knowledge_branch.py
  - docs/knowledge-branch.md
  - docs/capabilities.md
  - README.md
  - docs/implementation-prompts.md
---

# Prompt Record: Blob Download Availability Translation (Issue #21)

## Reproducible Prompt

> Fix GitHub Issue #21 in `fetch_knowledge_reference()` (`packages/github-collaboration/agent_knowledge_github/knowledge.py`) on a dedicated branch from `main`. Translate `GitHubError` (`unavailable_offline`, `rate_limited`, `auth_or_permission_denied`) consistently across branch commit, tree, index blob, and subsequent indexed document blob fetches via a shared helper: map `rate_limited` to `availability_status="unavailable_offline"` with `diagnostic_code="github_rate_limited"`, `unavailable_offline` to `"github_unavailable_offline"`, and `auth_or_permission_denied` to `availability_status="access_denied"` with `"github_access_denied"`. Discard any partial retrieval (`knowledge_commit=None`, `context_index_path=None`, `documents=None`, preserving `linked_task`). Keep other `GitHubError` codes (`not_found` after branch resolution, `http_error`, `response_limit`) and genuine malformed-content/path/size `ValueError`s raising. Do not modify `read_knowledge_document()`, `fetch_repository_context()`, `verify_proposal_against_remote()`, or `packages/shared-contracts/`. Add focused fault-injection tests at both index blob and subsequent document blob stages, run the full Python and npm test suites, update documentation/prompt records/ignored progress/local `team-knowledge-vault`, push the feature branch, and open a linked PR without merging.

## Key Actions

1. Added `_translate_retrieval_error()` in `packages/github-collaboration/agent_knowledge_github/knowledge.py` and applied it across all four `fetch_knowledge_reference()` GitHub API stages (commit resolution with `allow_not_found=True`, recursive tree fetch, `Context-Index.md` blob fetch, and subsequent indexed document blob fetches), distinguishing `github_rate_limited` from `github_unavailable_offline`.
2. Extended `KnowledgeBranchAPI` in `tests/test_knowledge_branch.py` with request tracking, `rate_limited` mode, `blob_failures`, and `blob_overrides`, and added four fault-injection test methods covering rate-limit vs offline diagnostics, index-blob failures (pinned and unpinned), subsequent-document failures discarding partial retrieval, and exception preservation for untranslated `GitHubError`s and malformed blob content.
3. Updated `docs/knowledge-branch.md`, `docs/capabilities.md`, `README.md`, and `docs/implementation-prompts.md` to document the `github_rate_limited` diagnostic code, blob-stage failure guarantees, and validation boundaries.

## Verified Outcomes

- `.venv/Scripts/python.exe -m pytest tests/test_knowledge_branch.py -v`: **8 passed, 21 subtests passed in 0.22s**.
- `.venv/Scripts/python.exe -m pytest -q`: **75 passed, 23 subtests passed in 48.69s**.
- `npm.cmd test`: **5/5 passed (3.02s)**.
- `npm.cmd run test:package`: **1/1 passed (18.97s)**.
- Verified limits: fault-injection tests prove contract-shaped responses for the enumerated mid-retrieval failures in `fetch_knowledge_reference()`; they do not prove global network reliability, live GitHub throttling, cross-account permissions, or arbitrary failure recovery.
