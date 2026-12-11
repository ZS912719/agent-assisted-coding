# Capability index

Inspect owning source and actual revision; this index does not establish live deployment or acceptance.

See the maintained [collaboration lifecycle and evidence map](collaboration-lifecycle.md) for the complete hypothetical scenario and per-stage verification boundaries, including which actual Codex observations used earlier Skill revisions.

| Capability | Source | Verification / limits |
| --- | --- | --- |
| Default single-repository collaboration | [Skill](../skills/github-agent-collab/SKILL.md), [acceptance](../skills/github-agent-collab/references/acceptance.md) | Whole-project feedback and explicit scope/task gates. Command/fixture and actual agent evidence are separate. |
| Sole public utility CLI | `agent_knowledge/commands.py`; [usage](optional-tools.md) | `tests/test_focused_cli.py`, clean installation checks. No generic query dispatcher, aliases or MCP. |
| Progress and REST | `packages/github-collaboration/agent_knowledge_github/progress.py`, `api.py` | `tests/test_progress_transport.py`, `tests/test_github_collaboration.py`. Own-author, idempotency, uncertainty; not exactly-once. |
| Indexed knowledge | `packages/github-collaboration/agent_knowledge_github/knowledge.py` | `tests/test_knowledge_branch.py`; known nested-index defect #20 remains separate. |
| Durable sync / proposals | `packages/sync-coordinator/` | `tests/test_sync_coordinator.py`, focused v1 backup/read-only/unknown-data tests. Single operator, bounded retry, no execution replay. |
| Data contracts | `packages/shared-contracts/` | `tests/test_shared_contracts.py`; data validation/digests remain, MCP framing removed. |
| Advisory review and CI | `agent_knowledge/overlap.py`, `_report.py`, `github_ci.py` | Review/report/CI fixtures. Provider function tools are internal. No model CI regressions; existing workflow startup failure disclosed. |
| Skill distribution | `package.json` | npm archive contains Skill/docs/examples only, no Python/executable/private state. |
| Local execution | External [stop-being-a-humain-api](https://github.com/ZS912719/stop-being-a-humain-api) | No external code/data changed. |
| Live physical acceptance | Historical #14 | Closed as not planned, not accepted; replacement task not created. Real multi-device/account evidence remains unrun. |
