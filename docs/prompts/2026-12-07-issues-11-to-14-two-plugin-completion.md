---
date: 2026-12-07
task: Complete Issues #11, #12, #13, and #14 (two-plugin separation, sync-coordinator, knowledge branch, and acceptance verification)
status: completed
model: Gemini 4 Neon (High)
issue: "#11, #12, #13, #14"
commit: "41ad98f..b62f71c (plus documentation commits)"
context_files:
  - docs/two-plugin-architecture.md
  - docs/decisions/0002-two-plugin-architecture.md
  - docs/capabilities.md
  - docs/local-execution.md
  - docs/github-collaboration.md
  - docs/sync-coordinator.md
  - docs/knowledge-branch.md
  - docs/two-plugin-acceptance.md
---

# Reproducible Prompt

> Proceed rapidly with Issue #11 and all remaining split issues (#12, #13, #14) using the
> recommended code boundaries on a local branch without pushing branches or merging PRs. Separate
> the MCP plugins into independently installable remote collaboration (`ak-github` via GitHub Issues,
> PRs, and a dedicated knowledge branch) and local multi-agent coordination (`ak-local` via local
> mailboxes), bridged by `sync-coordinator` (`ak-sync`). Document every self-decided code boundary
> and architectural direction on each corresponding GitHub Issue (#11–#14).

## Key Actions

1. Branched `feat/two-plugin-completion` from `feat/local-execution-plugin` (`2b1a89f`) and merged
   `docs/two-plugin-architecture` (`cdd37e1`), aligning `packages/shared-contracts` validators with
   Issue #9's conditional `knowledge-reference` (`1.0`) matrix, `synchronization-receipt` (`1.0`)
   `source_kind` (`execution_receipt` | `progress_intent`), and `knowledge-proposal` (`1.0`) (`41ad98f`).
2. Relocated local Git snapshot helpers (`git`, `revision`, `context_snapshot`) to
   `agent_knowledge/_git_local.py` (`8dffc51`) and extracted `packages/github-collaboration`
   (`agent-knowledge-github`, `ak-github`, 7 read-only / 8 writable tools, `bin/ak-github.cjs`,
   compat wrapper `agent_knowledge/github_tasks.py`) with zero process-control imports (`6f0ba32`,
   `f33a3ab`, `2304e2b`, `54b64ff`).
3. Implemented `packages/sync-coordinator` (`agent-knowledge-sync`, `ak-sync`, `bin/ak-sync.cjs`)
   with atomic temp+fsync+`os.replace` JSON queues, bounded backoff, `progress_intent` coalescing,
   automatic remote-state GET reconciliation for `reconciling`, conservative `confirmed-absent`
   parking, stale revision conflict detection, auth vs. outage handling, and `uncertain_execution`
   replay locks (`c278b89`, `9bb8f49`, `885efa6`).
4. Added cross-device dedicated knowledge branch workflow tests (`test_knowledge_branch.py`, `7bb1f8d`)
   covering commit-pinned retrieval, explicit `branch_missing` / `access_denied` /
   `unavailable_offline` / `stale_reference` responses, and `knowledge-proposal` (`1.0`) approval
   and compare-and-swap conflict gates.
5. Added the end-to-end two-plugin acceptance suite (`test_two_plugin_acceptance.py`, `b62f71c`),
   updated `tests/npm-launcher.test.cjs`, `tests/npm-package.test.cjs`, and
   `.github/workflows/github-first-checks.yml`, and published documentation and Issue #11–#14 comments.

## Verified Outcomes

- `.venv\Scripts\python.exe -m pytest -q tests/test_shared_contracts.py tests/test_local_execution.py tests/test_github_collaboration.py tests/test_sync_coordinator.py tests/test_knowledge_branch.py tests/test_two_plugin_acceptance.py tests/test_client_schema.py tests/test_github_tasks.py tests/test_github_ci.py tests/test_overlap.py tests/test_overlap_report.py tests/test_adapters.py`:
  **119 passed in 155.62s**.
- `npm.cmd test`: **5/5 passed**.
- `npm.cmd run test:package`: **1/1 passed** (offline archive install and CLI/MCP checks).
- Real two-device multi-account runs, live paid LLM provider calls, and remote branch pushes were not
  executed in this environment and are reported explicitly as unrun.
