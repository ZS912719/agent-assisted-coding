# Two-plugin isolation, outage reconciliation & cross-device acceptance (`#14`)

> Historical architecture/acceptance record. The current default is [Skill + gh/Git](github-first.md), with focused optional utilities and removed legacy CLI/MCP. Issue #14 was closed as not planned by user direction, not accepted; real physical two-device/account evidence remains unrun and a replacement task awaits separate creation. Older statements below describe their recorded revision.

This record documents the acceptance matrix, verified outcomes, explicit proved/not-proved boundaries, unrun live checks, and pre-merge assumptions/trade-offs across Issues #9–#14.

---

## 1. Acceptance matrix (`#9`–`#14`)

| Scenario / Issue | Command / Suite | Environment & Mode | Observed Result | Proved | Not Proved |
| --- | --- | --- | --- | --- | --- |
| v1 contract schemas & pure stdlib isolation (`#9`) | `pytest -q tests/test_shared_contracts.py` | Local `.venv` (Python 3.14.10), AST + unit | **4/4 passed** | Zero forbidden imports; `execution-request`, `execution-receipt`, `synchronization-receipt` (`execution_receipt`/`progress_intent`), `knowledge-reference` conditional matrix, `knowledge-proposal` validation | Runtime persistence or network reliability |
| `local-execution` isolation, scoped writes, reconciliation (`#10`) | `pytest -q tests/test_local_execution.py` | Local `.venv`, stub/real `Popen` subprocesses, base-Python `--prefix` probe (clean staged copies + pip `TEMP`/`TMP` isolation) | **12/12 passed** | Independent offline install with zero `packages/*/build` side effects; 30-tool `ak-local mcp`; all 5 adapters' `read_only`/`scoped_write` + bypass rejection; write-boundary audit; `base_commit` drift block; atomic serialized check-and-reserve under two-thread barriers (identical `request_id` & same-Issue); live-attempt preservation across concurrent reconcile/export/unrelated task startup; cross-process owner liveness/death; `uncertain_execution` park + interrupted materialization blocking replay + CLI/Tk GUI reconciliation; `?mode=ro` legacy inspect/migrate | Real paid LLM providers (`codex`, `claude`, `deepseek`, `antigravity`, `opencode`), OS sandbox against adversarial same-user processes |
| `github-collaboration` zero-process isolation & APIs (`#11`) | `pytest -q tests/test_github_collaboration.py` | Local `.venv`, simulated GitHub API, `git` stripped from `PATH`, clean staged copies + pip `TEMP`/`TMP` isolation | **5/5 passed** | Zero AST/runtime process calls; standalone `--prefix` install with `agent_knowledge_local` absent; 7/8-tool `ak-github mcp` without `.local/`; PR/context/knowledge reads; `report_progress` idempotency/ambiguity; error classification | Live GitHub permissions, rate limits, third-party plugins |
| `sync-coordinator` outage queue & reconciliation (`#12`, **CLOSED**) | `pytest -q tests/test_sync_coordinator.py` | Local `.venv`, fault-injected API simulator | **9/9 passed (2 subtests)** | Zero `agent_knowledge_local`/`subprocess`/`sqlite3` imports; offline continuity; accepted-write timeout 0-duplicate reconcile; conservative confirmed-absent park; target-repo binding enforcement; pre-publish remote conflict detection; monotonic `sequence` ordering + strict same-second causal precedence (both ID orders) + receipt coalescing of pending intents; `reconciling` backoff + `max_attempts` ceiling; 401/403 stop; `uncertain_execution` lock | Arbitrary power-loss filesystem durability, exactly-once remote guarantees |
| Cross-device knowledge branch (`#13`, **CLOSED**) | `pytest -q tests/test_knowledge_branch.py` | Local `.venv`, simulated branch API + process guards | **4/4 passed** | Commit-pinned retrieval parity across two isolated instances; SHA-256 tamper detection; `branch_missing`/`access_denied`/`unavailable_offline`/`stale_reference` (including dangling `missing_indexed_document` links); `knowledge-proposal` human gate + `conflict_stale_revision` | Live remote branch creation, multi-account GitHub branch protections |
| End-to-end two-plugin & simulated two-device flow (`#14`) | `pytest -q tests/test_two_plugin_acceptance.py` | Local `.venv`, base-Python `--prefix` installs (clean staged copies + pip `TEMP`/`TMP` isolated) + real Git workspace + `Popen` child + simulated GitHub | **4/4 passed** | Single clean combined `#9–#14` run (**38 passed, 2 subtests** in 133.33s, 0 `build/` artifacts); Local-only / collaboration-only / full+sync independent installs; Device A local scoped write + mailbox dry-run during outage -> reconnect reconciliation -> Device B process-free Issue/PR/knowledge retrieval; simultaneous-start serialized reservation + live child + same-second order regressions | Real two-device multi-account GitHub run, real provider models, hosted Actions |
| Legacy GitHub/CI/Overlap/Adapter/Schema regression | `pytest -q tests/test_client_schema.py tests/test_github_tasks.py tests/test_github_ci.py tests/test_overlap.py tests/test_overlap_report.py tests/test_adapters.py` | Local `.venv` (no live model calls) | **91/91 passed** | Preserved `TaskTools` 4/5-tool compat, `_git_local` separation, direct DeepSeek API overlap validation, CI workflow structure | Live DeepSeek API or GitHub Actions execution |
| npm launcher & offline packed archive | `npm.cmd test` & `npm.cmd run test:package` | Node v26.13.1 + Python 3.14.10 | **5/5** and **1/1 passed** | `ak`, `ak-local`, `ak-github`, `ak-sync` launchers and offline packed install without creating `.local/` during discovery | Global npm registry publishing |

---

## 2. Explicit non-live / unrun boundary

The following items were **not** executed in this environment and are never inferred from mocked or single-workstation passes:
- Real two-device execution across two physically separate workstations (same-account or independent-account GitHub tokens).
- Live paid LLM provider execution (`codex`, `claude`, `deepseek`, `antigravity`, `opencode`) or hosted GitHub Actions workflow runs.
- Creation or pushing of a live remote `team-knowledge-vault` branch or PR merge on `origin`.

---

## 3. Unstated assumptions & implicit trade-offs (pre-merge disclosure)

1. **GitHub REST API tree size limit**: Process-free `get_context` and `get_knowledge_reference` rely on `/git/trees/{commit}?recursive=1` and reject truncated trees (`truncated: true`) instead of falling back to paginated subtree walks or local Git; very large repositories would require explicit subtree traversal or narrowed `document_paths`.
2. **Atomic JSON queue vs. SQLite in `sync-coordinator`**: `SyncQueueStore` stores per-item JSON files (`temp + fsync + os.replace`) rather than SQLite so `sync-coordinator` adds zero database runtime state, trading multi-process concurrent queue writes for simple single-operator atomic file replacement.
3. **Conservative confirmed-absent default**: When a write timed out (`reconciling`) and automatic remote GET confirms no comment exists, `SyncCoordinator` defaults to `ambiguous_remote` (`requires_human_action: true`) rather than auto-reposting, prioritizing duplicate prevention over unattended recovery unless `--allow-repost-confirmed-absent` is passed.
4. **Compatibility shim surface**: `agent_knowledge/github_tasks.py` preserves `TaskTools` with the legacy 4/5-tool signature (`ak github` -> `DeprecationWarning`, `.local/github-receipts` default) while new `ak-github` (`CollaborationTools`) exposes the 7/8-tool stateless surface; removing legacy wrappers is deferred to `1.0.0`.
5. **Local branch layering**: `feat/two-plugin-completion` merges `docs/two-plugin-architecture` (#9 review fixes) and `feat/local-execution-plugin` (#10) locally without pushing to `origin` or merging into `main`; any PR merge into `main` must preserve the ordering or consolidate #9–#14 cleanly.
