# Capability index

This index guides retrieval. Verify behavior in the cited implementation and tests at the
revision being reviewed; an entry is not proof of completeness or live deployment.

| Capability | Entry / implementation | Verification | Limits |
| --- | --- | --- | --- |
| Versioned, reviewed knowledge | `agent_knowledge/service.py`, `knowledge.py`; [workflow](workflow.md) | `tests/test_workflow.py` | Operator-controlled acceptance and publication |
| Local team tasks and approval | `agent_knowledge/team.py`; [onboarding](team-onboarding.md) | `tests/test_team.py`, `test_team_transports.py` | Local SQLite, OS ownership and work leases |
| Local provider scheduling | `agent_knowledge/scheduler.py`, `adapters.py`; [mailboxes](mailboxes.md) | `tests/test_scheduler.py`, `test_adapters.py` | Foreground clients; uncertain work needs reconciliation |
| OpenCode connection | `agent_knowledge/opencode.py`; [setup](opencode.md) | `tests/test_opencode.py` | Model authentication configured separately |
| Read-only remote knowledge | `agent_knowledge/remote.py`; [two-device test](two-device-test.md) | `tests/test_remote.py` | No remote task mutations or distributed scheduling |
| GitHub-first tasks and progress | `packages/github-collaboration/`, `agent_knowledge/github_tasks.py`; [github-collaboration](github-collaboration.md), [usage](github-first.md) | `tests/test_github_collaboration.py`, `test_github_tasks.py` | Process-free REST/MCP (`ak-github`); explicit executor; no atomic claims; remote writes opt in |
| Feature overlap review | `agent_knowledge/overlap.py`, `overlap_report.py`, `_git_local.py`; [usage](overlap-review.md) | `tests/test_overlap.py`, `test_overlap_report.py` | Direct DeepSeek API (`deepseek-flash`); advisory; validated tool/JSON report; incomplete checks fail explicitly |
| Actions overlap automation | `agent_knowledge/github_ci.py`, `.github/workflows/feature-overlap.yml`; [setup](github-actions.md) | `tests/test_github_ci.py` | Trusted opt-in, separate publisher; direct DeepSeek API without Node/harness CLI |
| Two-plugin architecture & contracts | [architecture spec](two-plugin-architecture.md), [Decision 0002](decisions/0002-two-plugin-architecture.md) | `tests/test_shared_contracts.py` | Defines single owners, dependency isolation, and `1.0` contracts across `#9`–`#14` |
| Isolated `local-execution` & `shared-contracts` | `packages/shared-contracts/`, `packages/local-execution/`; [local execution](local-execution.md) | `tests/test_shared_contracts.py`, `tests/test_local_execution.py` | Stub-agent & local process boundaries; real paid LLM providers and multi-device live runs pending |
| Isolated `github-collaboration` (`ak-github`) | `packages/github-collaboration/`; [github collaboration](github-collaboration.md) | `tests/test_github_collaboration.py`, `tests/npm-launcher.test.cjs` | Process-free GitHub APIs & simulated tests; live multi-account GitHub permission matrix not run locally |
| Outage queue & reconciliation (`ak-sync`) | `packages/sync-coordinator/`; [sync coordinator](sync-coordinator.md) | `tests/test_sync_coordinator.py` | Atomic JSON queue & injected fault tests; arbitrary power-loss durability not proved |
| Cross-device knowledge branch (`#13`) | `packages/github-collaboration/` (`knowledge.py`), `packages/sync-coordinator/`; [knowledge branch](knowledge-branch.md) | `tests/test_knowledge_branch.py` | Commit-pinned simulated retrieval & proposal gate; live remote knowledge branch not pushed |
| Two-plugin acceptance matrix (`#14`) | [two-plugin acceptance](two-plugin-acceptance.md) | `tests/test_two_plugin_acceptance.py`, `npm test`, `npm run test:package` | Covers isolated installs, process guards, outage reconciliation & simulated two-device flow; real two-device run pending |

When adding a capability, add its implementation, meaningful checks, and limits in the same PR.
Do not copy runtime status or secrets into this document.
