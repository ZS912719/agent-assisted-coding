---
date: 2026-12-06
task: Isolate the local execution MCP plugin and retain local mailboxes (Issue #10)
status: completed
model: Gemini 4 Neon (High)
issue: 10
commit: feat/local-execution-plugin (59f8553, b852b52, d802cb7, 9a4b352, 0bce4e5, 270308b, docs commit)
context_files:
  - docs/two-plugin-architecture.md
  - docs/decisions/0002-two-plugin-architecture.md
  - docs/local-execution.md
  - docs/capabilities.md
  - docs/implementation-prompts.md
  - packages/shared-contracts/agent_knowledge_contracts/contracts.py
  - packages/local-execution/agent_knowledge_local/executor.py
  - packages/local-execution/agent_knowledge_local/receipts.py
  - packages/local-execution/agent_knowledge_local/reconcile.py
  - packages/local-execution/agent_knowledge_local/legacy.py
  - packages/local-execution/agent_knowledge_local/settings.py
  - packages/local-execution/agent_knowledge_local/cli.py
---

# Reproducible Prompt — Issue #10 (`local-execution` & `shared-contracts`)

## Prompt

> Check Issue #10, verify remote branches, open Issues, and open PRs, and clarify all open
> operational decisions before editing code. Branch locally from `docs/two-plugin-architecture`
> (`1a62cab`) into `feat/local-execution-plugin` without pushing remote branches or opening/merging
> a PR, and post an explicit execution assignment (`local-author-1` / `workstation-primary`,
> `ZS912719`) on Issue #10 (`in_progress` -> `in_review`).
>
> Extract `packages/shared-contracts` (`agent-knowledge-contracts`, pure Python 3.12+ stdlib v1
> schemas/validators, errors, canonical digests, and `serve_client`) and `packages/local-execution`
> (`agent-knowledge-local`, `ak-local` CLI/MCP). Retain local mailboxes, scheduler, legacy local
> knowledge mode (`service.py`, `knowledge.py`), read-only HTTPS (`remote.py`), and all five
> foreground adapters (`codex`, `claude`, `deepseek`, `antigravity`, `opencode`) for `read_only`
> and `scoped_write` without permission-bypass switches. Deprecate merged legacy entry points
> (`ak`, `ak-coordinate`, `ak-schedule`, `ak github`) starting in `0.2.0` with scheduled removal
> in `1.0.0`.
>
> Enforce `execution-request` (`1.0`) task/workspace/permission boundaries (`base_commit`,
> `allowed_paths`, pre-launch uncertain-execution replay blocking), persist immutable
> `execution-receipt` (`1.0`) records and offline handoff files through GitHub outages, provide
> strictly read-only `.local/` inspection and explicit manual migration (`legacy inspect`/`migrate`),
> and expose human reconciliation via both `ak-local reconcile` CLI and an extended Tk GUI tab in
> `settings.py`. Update npm packaging (`ak-local`), tests, docs, `LOCAL_PROGRESS.md`, and local
> `team-knowledge-vault`.

## Key Actions

1. Created `feat/local-execution-plugin` from `docs/two-plugin-architecture` (`1a62cab`) and posted
   Issue #10 assignment comment `7461952167`.
2. Extracted `packages/shared-contracts` (`59f8553`) with zero forbidden stdlib/runtime imports.
3. Extracted `packages/local-execution` and live `sys.modules` compatibility shims in
   `agent_knowledge/` (`b852b52`).
4. Implemented `adapters.py` write-mode contracts, `receipts.py` (`ReceiptStore`), and
   `executor.py` (`LocalExecutor`) (`d802cb7`).
5. Implemented `legacy.py` (`?mode=ro` inspection + verbatim migration, connection-close fix
   `0bce4e5`), `reconcile.py`, extended `settings.py` Tk GUI, `LocalExecutionMcpClient`,
   `ak-local` CLI, and `bin/ak-local.cjs` (`9a4b352`).
6. Added `tests/test_shared_contracts.py`, `tests/test_local_execution.py`, and updated
   `tests/npm-launcher.test.cjs` / `tests/npm-package.test.cjs` (`270308b`).
7. Documented usage, examples, and reproducible prompts without absolute paths or secrets.

## Verified Outcomes

- `python -m unittest discover -s tests -p "test_shared_contracts.py" -v`: 4/4 passed.
- `python -m unittest discover -s tests -p "test_local_execution.py" -v`: 9/9 passed (AST isolation,
  offline `--prefix` pip install without `agent_knowledge` or `GH_TOKEN`, all 5 clients, stub
  subprocess `scoped_write` / out-of-bounds / `read_only` / `base_commit` drift / timeout
  `uncertain_execution` + replay blocking, Tk GUI reconciliation, outage scheduler continuity,
  strictly read-only legacy inspect/migrate, deprecation warnings).
- `python -m unittest discover -s tests -p "test_client_schema.py" -v`: 2/2 passed.
- `npm.cmd test`: 5/5 passed (0 skipped).
- `npm.cmd run test:package`: 1/1 passed (offline packed archive `ak` and `ak-local` verification).
- Gap: global Python 3.12 lacks `pytest`, so legacy pytest-only test files were not executed here.
