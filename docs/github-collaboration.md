# GitHub collaboration plugin (`ak-github`)

This is the optional CLI/MCP API reference. Start with [Skill + gh/Git](github-first.md) for ordinary coding-agent collaboration; use [optional utilities](optional-tools.md) only for the capability needed. The first simplification pass preserves these interfaces, schemas and data. MCP remains optional, with unchanged seven/eight-tool discovery.

The `github-collaboration` subpackage (`packages/github-collaboration`, distribution `agent-knowledge-github`) provides process-free GitHub Issue, Pull Request, repository context, and pinned shared-knowledge branch access over stdio MCP and CLI without local process control, local Git subprocesses, or SQLite initialization.

Authoritative boundaries are defined in [the two-plugin architecture specification](two-plugin-architecture.md) and [Decision 0002](decisions/0002-two-plugin-architecture.md).

---

## 1. Installation and independent startup

Install `shared-contracts` and `github-collaboration` independently without `local-execution`, Git, or SQLite:

```powershell
python -m pip install --no-build-isolation --no-deps ./packages/shared-contracts ./packages/github-collaboration
ak-github --repo OWNER/REPO methods
```

Or run directly from the repository checkout / npm launcher (`bin/ak-github.cjs`):

```powershell
ak-github --check-runtime
ak-github --repo OWNER/REPO mcp
```

Startup invariants:
- `ak-github --check-runtime` verifies Python 3.12+ only and does **not** require Git.
- `ak-github` is **stateless by default**: `--help`, `methods`, `mcp` discovery, read-only calls, and default writes create zero `.local/` directories, zero SQLite databases, and zero local cache files.
- Non-sensitive write receipts are written only when `--receipts-dir <path>` is explicitly supplied; tokens and local paths are never written to receipts or error messages.

---

## 2. Permissions & authentication UX

`ak-github` reads `GH_TOKEN` or `GITHUB_TOKEN` from the process environment (inheriting private host credentials rather than storing tokens in Git or MCP config files).

Minimum GitHub fine-grained token permissions:
- **Read-only discovery / retrieval (`ak-github mcp` without `--allow-writes`)**:
  - `Contents: Read` (repository context and knowledge-branch reads)
  - `Issues: Read`
  - `Pull requests: Read`
- **Opt-in progress publication (`--allow-writes`)**:
  - Add `Issues: Write` (still requires explicit `--allow-writes` CLI opt-in).

Error classification (`GitHubError.code`):
- `auth_or_permission_denied` (HTTP 401/403 non-rate-limit): surfaces permission guidance; never treated as a transient offline outage.
- `rate_limited` (HTTP 429 or `X-RateLimit-Remaining: 0`): transient throttling.
- `unavailable_offline` (network error / timeout / 5xx on `GET`): remote service unreachable; never instructs `local-execution` to cancel authorized local work.
- `uncertain_write` (network error / timeout / 5xx on non-`GET`): never auto-replayed or recorded as a success receipt.

---

## 3. Public tool surface & deprecation mapping

`CollaborationTools` exposes 7 read-only tools by default (8 with `--allow-writes`) over MCP `2025-06-18` (`serverInfo.name = "agent-knowledge-github"`):

| Tool | Mode | Behavior |
| --- | --- | --- |
| `list_tasks` | Read-only | Open Issues (excluding PRs), optional `assignee` filter, full pagination |
| `get_task` | Read-only | One Issue + canonical `task_digest` + all comments; rejects PR numbers |
| `related_work` | Read-only | All open Issues and PRs for manual/advisory overlap inspection |
| `get_pull_request` | Read-only | PR metadata, `base`/`head` SHAs, repository match check, linked `#issue` numbers |
| `get_context` | Read-only | Process-free GitHub REST tree/blob read of committed Markdown (`AGENTS.md`, `docs/capabilities.md`, `docs/github-first.md`, `docs/decisions/*.md`) |
| `get_knowledge_reference` | Read-only | Process-free `knowledge-reference` (`1.0`) resolution pinned to a 40-char `knowledge_commit` (explicit `branch_missing`, `access_denied`, `unavailable_offline`, `stale_reference` on failure) |
| `read_knowledge_document` | Read-only | Read one UTF-8 file pinned to a 40-char `knowledge_commit` with optional `expected_sha256` verification |
| `report_progress` | `--allow-writes` | Single own-author marker (`<!-- agent-knowledge:progress:OWNER/REPO:N -->`), `content-sha256` idempotency, optional `operation_id`, ambiguity refusal, never edits other authors' comments |

Legacy compatibility:
- `agent_knowledge/github_tasks.py` delegates to `agent_knowledge_github` while preserving the 4/5-tool `TaskTools` compatibility signature for existing callers (`github_ci.py` and legacy `ak github`).
- Local Git helpers (`git()`, `revision()`, `context_snapshot()`) live in `agent_knowledge/_git_local.py` for `overlap.py` / CI only; `github-collaboration` never imports `_git_local.py` or `subprocess`.
- Legacy `ak github` emits `DeprecationWarning` from `0.1.0` pointing to `ak-github` (planned removal in `1.0.0`).

Identical content never causes a remote write. When an explicit requested `operation_id` differs from the existing comment's ID (including a missing remote ID), `report_progress` returns `changed: false`, `outcome: "rejected_duplicate"`, the actual remote `operation_id`, and `requested_operation_id`. It does not update the remote marker to the new ID. Repeating the same operation, or omitting the operation ID, retains the existing no-op behavior (`outcome: "unchanged"`). The return value is the rejection receipt; it does not post an extra GitHub comment.

---

## 4. Validation summary

### What this proves
- Static AST audits and runtime process-call guards (`subprocess.Popen`, `subprocess.run`, `os.system`, `os.popen`) confirm `packages/github-collaboration` never invokes process-control APIs or local Git/SQLite dependencies.
- Isolated `--prefix` installs with `git` removed from `PATH` confirm `ak-github` activates independently with `agent_knowledge` and `agent_knowledge_local` absent, exposes 7/8 tools cleanly over stdio MCP, and creates zero `.local/` artifacts.
- Simulated GitHub API tests verify full pagination, PR reading, process-free context/knowledge retrieval, truncated-tree rejection, own-author progress idempotency/ambiguity refusal, error classification, and token/path redaction.

### What this does NOT prove
- A clean dependency graph and mocked API suite do not constitute an OS sandbox, verify arbitrary third-party plugins, or prove live GitHub permission combinations, rate-limit behavior, or multi-device network reliability (tracked in [two-plugin acceptance](two-plugin-acceptance.md)).
