# Single-repository GitHub-first workflow

Follow the [Skill](../skills/github-agent-collab/SKILL.md), [phase commands](../skills/github-agent-collab/references/commands.md) and [AC1–AC12](../skills/github-agent-collab/references/acceptance.md). The order is remote reads, whole-project feedback, explicit scope question, wait for the developer, related recheck, confirmed task creation/reuse, metadata verification/link, then implementation.

All repository Issue/PR metadata includes closed/merged history; read relevant requirements/blocker/handoff comments, not necessarily every historical comment. Report time/coverage/missing information and evidence links. Partial results do not complete the gate. Assignment, PR submission and Issue closure do not prove active development, completion or acceptance.

No task or feature code writes before confirmation. Default assignee is the current gh login on the target host, verified before publication; only developer-specified existing milestones are used. Creation, assignment and milestone updates are independent writes. Preserve the same Issue and pause on partial success or uncertainty; read back content and metadata and provide its link before coding. Relevant conflicts after confirmation require reconfirming only the affected scope; unrelated changes do not restart all confirmation. Neither assignment nor comments provide a distributed lock.

Issues own confirmed requirements, PRs delivery and reviewed Markdown durable context. A verified task plus the implementation request and confirmed scope permits work without another approval ritual, but does not authorize merge/release/paid models or permission expansion. Material scope changes update the original task after reconfirmation. Preserve source/knowledge commits and evidence; never synchronize credentials, live sessions, private queues or SQLite/WAL.

[agent-collab](optional-tools.md) is a focused optional Python CLI. Generic legacy command entry points and MCP are removed; [Decision 0003](decisions/0003-skill-first-collaboration.md) supersedes their staged compatibility proposal. Historical two-plugin records remain for context; local execution is external.

#14 was closed as not planned, not accepted. Real multi-device/account evidence is unrun and a replacement task awaits separate creation. #20 remains independent. Actual Codex behavioral evidence must be separated from mock command and live GitHub evidence; installing a CLI does not enforce compliance.
