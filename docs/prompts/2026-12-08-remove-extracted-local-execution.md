---
date: 2026-12-08
task: Remove extracted local-execution plugin from agent-knowledge-management
status: completed
model: Gemini 4 Neon (High)
issue: n/a
commit: 925739aeefa213bff01eeba4c9edf6415e505782
context_files:
  - pyproject.toml
  - package.json
  - bin/runtime.cjs
  - agent_knowledge/cli.py
  - agent_knowledge/_compat.py
  - agent_knowledge/mcp.py
  - agent_knowledge/overlap.py
  - agent_knowledge/overlap_report.py
  - .github/workflows/github-first-checks.yml
  - tests/npm-launcher.test.cjs
  - tests/npm-package.test.cjs
  - README.md
  - docs/capabilities.md
---

# Prompt Record: Remove Extracted Local Execution Plugin

## Reproducible Prompt

> After extracting `packages/shared-contracts` and `packages/local-execution` (`ak-local`) to `https://github.com/ZS912719/stop-being-a-humain-api.git` and verifying v1 smoke checks, remove `local-execution` cleanly from `agent-knowledge-management` with zero breaking changes to `shared-contracts`, `github-collaboration` (`ak-github`), `sync-coordinator` (`ak-sync`), `overlap.py`, `github_ci.py`, or npm packaging/launcher tests.

## Key Actions

1. Pointed `agent_knowledge/mcp.py` to `agent_knowledge_contracts.mcp` and relocated `redact()` into `agent_knowledge/overlap.py` (updating `overlap_report.py`).
2. Updated `agent_knowledge/cli.py` to keep `ak github` working while returning a clear migration message for removed local execution commands, and removed `ak-local`, `ak-coordinate`, and `ak-schedule` from `_compat.py`, `pyproject.toml`, `package.json`, and `bin/runtime.cjs`.
3. Removed `packages/local-execution/`, `bin/ak-local.cjs`, 18 obsolete local-execution shims in `agent_knowledge/`, and 16 local-execution-only test files in `tests/`.
4. Updated `.github/workflows/github-first-checks.yml`, `tests/npm-launcher.test.cjs`, `tests/npm-package.test.cjs`, `README.md`, and `docs/capabilities.md`.

## Verified Outcomes

- Verified remaining pytest suites (`test_shared_contracts.py`, `test_github_collaboration.py`, `test_sync_coordinator.py`, `test_knowledge_branch.py`, `test_github_tasks.py`, `test_github_ci.py`, `test_overlap.py`, `test_overlap_report.py`): **71 passed, 2 subtests passed in 52.09s**.
- Verified `npm.cmd test`: **5/5 passed**.
- Verified `npm.cmd run test:package`: **1/1 passed**.
