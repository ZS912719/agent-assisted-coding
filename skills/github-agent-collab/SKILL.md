---
name: github-agent-collab
description: Coordinate an authorized coding task through GitHub Issues, PRs and commit-pinned Markdown using gh and Git. Use for task preflight, progress reporting and handoffs across coding-agent sessions.
---

# GitHub Agent Collab

Use GitHub Issues for requirements and progress, PRs for delivery, and reviewed repository Markdown for durable decisions. The base workflow needs only `gh`, Git and the coding agent's normal editing tools. No Python package, Node runtime, MCP connection, separate knowledge branch or model-provider key is required.

Read [command examples](references/commands.md) when performing preflight, recording a handoff or publishing completion evidence. Examples are parameterized; use the actual target repository and task. Follow its instructions and the user's existing authorization rather than importing this project's assignees or deployment choices.

## Before implementation

1. Inspect local status, the configured remote and its current refs. Fetch and compare before choosing the source revision. Preserve user changes; do not reset, stash, switch over dirty work or overwrite branches automatically. If remote checks fail, pause new implementation. Previously authorized work may continue offline only within its unchanged scope; record that remote freshness could not be established.
2. Read the Issue body **and all comment pages**, linked PRs and related open work. Search closed work when it may contain an existing implementation or decision. Listing related work is discovery, not semantic duplicate detection: inspect callers, configuration, implementation and tests before deciding to reuse or implement.
3. If no matching task exists, propose a single-responsibility Issue with goal, scope, exclusions, acceptance criteria and validation. Create it only within the user's authorization. Resolve missing boundaries and execution allocation before writing code. GitHub assignees identify accountable people; name one executor separately. Neither an assignment nor a progress comment is an atomic lock or permission for unrelated work.
4. Record the repository, Issue, source commit, relevant comment IDs/links and the requirements actually confirmed. Read instructions and selected knowledge files at recorded commits, using `git show`, not a moving branch name on every read. Knowledge can live alongside code or on an existing configured branch; do not create or publish a branch as a side effect. A commit fixes content identity, not correctness or approval.

## During work and handoff

- Re-read the Issue/comments and PR head before publishing a result or resuming after a handoff. Changes to scope, acceptance or executor require explicit confirmation from the authorized decision-maker; a new comment alone does not silently expand the task. Record accepted changes in the Issue body or an explicit requirements record. The optional CLI's `task_digest` covers Issue number/title/body/state, **not comments**.
- At meaningful changes, publish a concise status (`in_progress`, `blocked`, `in_review`, `done`), source commit, evidence and unresolved work if publication is authorized. Ordinary `gh issue comment` is enough; do not require a bot, heartbeat, model review or continuously updated summary.
- A handoff names the next executor, uncommitted/unfinished work, source and knowledge commits, accepted requirements, blockers and next action. Reconcile ownership before the next executor starts; do not automatically reclaim stale work.

## Completion

Give the implementation commit/PR, checks and their results, what those checks prove, what remains unrun, and open risks. List implicit assumptions and tradeoffs before any merge. Open PRs as drafts unless the user requests otherwise. Do not equate implementation, tests, PR creation, merge, release or Issue closure. Close an Issue only when authorized and its acceptance is satisfied; a scope cancellation must be recorded as such, never as a passing test.

Preserve useful conclusions in reviewed Markdown. Use links to code/revisions and evidence; do not copy credentials, local queues, SQLite/WAL, private drafts or live agent sessions into shared context. A proposed change to shared knowledge still follows its repository's approval policy.

## Failure handling

- **Read unavailable / pagination incomplete:** report blocked or incomplete; an API error is not an empty task list. Do not silently substitute stale local data for current requirements.
- **Write timeout / uncertain result:** inspect remote comments or PRs for the intended effect before retrying. Do not claim success or blindly replay. If unresolved, stop dependent publication and ask for reconciliation. Never replay an uncertain agent execution.
- **401/403 permission failure:** stop dependent requests and report required access privately. Do not retry as an outage or print tokens. For rate limits, wait until GitHub's retry/reset guidance permits another bounded attempt; report persistent failure.
- **Stale requirements, PR head or knowledge / missing document:** report the mismatch and re-evaluate before publication. Do not overwrite newer results or represent partial context as complete. Existing nested knowledge indexes have a separately tracked CLI defect; no fallback may hide a retrieval error.

## Optional utilities

Only select extra tools for a concrete need: `ak-github ... call report_progress` for idempotent own-author summaries, pinned knowledge APIs for index/digest checks, `ak-sync` for a durable private queue and reconciliation, or `ak-overlap`/Actions for explicitly requested advisory model review. Consult the project's optional CLI documentation before installation. Plain gh comments do not inherit those tools' retry/idempotency guarantees. Old CLI/MCP interfaces remain compatible, but installing or connecting them is not part of this Skill's base workflow.
