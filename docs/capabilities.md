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
| GitHub-first tasks and progress | `agent_knowledge/github_tasks.py`; [usage](github-first.md) | `tests/test_github_tasks.py` | Explicit executor; no atomic claims; remote writes opt in |
| Feature overlap review | `agent_knowledge/overlap.py`, `overlap_report.py`; [usage](overlap-review.md) | `tests/test_overlap.py`, `test_overlap_report.py` | Direct DeepSeek API (`deepseek-flash`); advisory; validated tool/JSON report; incomplete checks fail explicitly |
| Actions overlap automation | `agent_knowledge/github_ci.py`, `.github/workflows/feature-overlap.yml`; [setup](github-actions.md) | `tests/test_github_ci.py` | Trusted opt-in, separate publisher; direct DeepSeek API without Node/harness CLI |
| Two-plugin architecture & contracts | [architecture spec](two-plugin-architecture.md), [Decision 0002](decisions/0002-two-plugin-architecture.md) | Reviewed contract & matrix (Issue #9) | Architecture contract; `#10` extracted `shared-contracts` and `local-execution`; `#11–#14` pending |
| Isolated `local-execution` & `shared-contracts` | `packages/shared-contracts/`, `packages/local-execution/`; [local execution](local-execution.md) | `tests/test_shared_contracts.py`, `tests/test_local_execution.py` | Stub-agent & local process boundaries; provider execution, `#11` collaboration extraction, `#12` sync, `#13` knowledge branch, and `#14` two-device acceptance pending |

When adding a capability, add its implementation, meaningful checks, and limits in the same PR.
Do not copy runtime status or secrets into this document.
