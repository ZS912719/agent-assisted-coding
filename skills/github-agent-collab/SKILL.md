---
name: github-agent-collab
description: Coordinate a single-repository coding task with gh and Git. Report task-specific progress, confirm scope, verify the Issue, then implement and leave evidence-backed handoffs.
---

# GitHub Agent Collab

Base use needs only gh, Git and a coding agent. Optional utilities do not enforce this workflow. Support one explicitly identified repository on its target GitHub host; multi-repository projects are outside this version. Read [commands](references/commands.md) for the applicable phase and [acceptance scenarios](references/acceptance.md) for validation.

## Repository read scope

- **Routine task** — use the task-specific search below.
- **Handoff** — summarize active Issues and PRs, changes in the requested recent window, and evidenced blockers. Use the last verified handoff as the cutoff when available, otherwise disclose a seven-day window. Read discussions that affect the handoff. State the window and coverage and mark missing results as unknown. Expand to full history only if requested.
- **Explicit full repository review** — read all open and closed Issue and PR metadata, including merged PRs, through the last page of both collections. Read discussions needed to substantiate findings. Claim full metadata coverage only after both collections finish successfully.

For each mode, report failed or incomplete reads and pause work that depends on the missing data. A partial summary may still describe successfully verified findings. A request for an audit or handoff grants read scope only.

## Required order for features, bug fixes and refactors

**Remote reads → task-specific progress feedback → current implementation walkthrough → explicit scope question → wait for developer confirmation → related-state recheck → create/reuse task → verify task writes → implementation.**

1. Inspect local status, configured remotes, remote changes and repository instructions. Fetch and compare before choosing commits. Preserve user changes; never automatically reset, stash or overwrite branches. Verify target host/repository. Read errors or incomplete pagination are incomplete checks, never empty lists.
2. By default, search this repository for the requested behavior and affected paths separately across open and closed Issues and PRs, including merged work. Check local path history for references that text search misses. Follow all matching pages, relevant links and discussions, including requirements, blockers and handoffs. Report read time, queries, coverage, gaps and evidence links. Summarize related open work, owners, milestones, blockers, unknowns and closed/merged outcomes. Never claim repository-wide coverage from search. If a necessary lookup fails or is incomplete, report the gap and pause dependent work. Assignment alone does not establish activity, a PR does not establish completion and closure does not establish acceptance.
3. Inspect related Issues/PRs, historical work and actual code/callers/tests for overlap. Present reuse, extension or split options when applicable; titles alone are not duplicate detection. Before asking for scope, give a concise, structured walkthrough of the **current implementation**. Trace only the affected blocks and necessary upstream and downstream calls. Cite relevant files, symbols or tests. Consider all four dimensions:

   - **Business flow** — trigger, main steps, decision points, failure paths and outcomes.
   - **Data flow** — inputs, transformations, storage and destinations, including external calls.
   - **Transaction boundaries** — where transactions begin, commit or roll back, and which side effects fall outside them.
   - **Module responsibilities** — which module owns each step and how the modules call or depend on one another.

   Scale the explanation to risk and complexity. A typo or similarly small edit can use one evidence-backed sentence. For ordinary changes, explain the relevant flow and ownership together where that reads clearly. For risky changes, make transaction boundaries, retries, uncertain outcomes and external effects explicit. Omit empty headings and dimensions that do not affect the decision. Flag material unknowns and explain what the evidence cannot establish. Never infer a transaction from a write alone. Use Mermaid when it clarifies a flow or boundary.

   Explain which affected callers or consumers may break and which contracts or behavior must stay stable. Include older consumers, existing data and partial failures when relevant. For major changes, compare a smaller viable option and the expected benefit against development, maintenance and operating costs. Explain recovery and rollback limits, including irreversible changes where relevant. Cite prior decisions only when supported by a traceable source. Recommend deferral if the expected benefit does not justify the cost. Surface material risks and unknowns in this walkthrough before requesting confirmation.

   **After both reports**, carry forward the developer's confirmed goal, included and excluded scope, exception handling and acceptance/validation. Ask only about unresolved decisions, grouping them in one request. When an explicit confirmation gate still applies, ask the developer to confirm the consolidated scope in one reply, even if all details are supplied. Do not ask them to restate decisions. Honor repository rules and any separate authorization gates. If confirmation is pending, stop and wait for an explicit answer: silence, timeout, or a follow-up question is not confirmation. Read-only checks and chat drafts are allowed while waiting; task writes and implementation are not.
4. After confirmation, re-read task-related Issues/PRs, executor assignment and remote source revision. New duplicate work, executor conflicts or changes affecting scope require explaining the delta and reconfirming the affected part. Unrelated changes only update the progress record; do not repeatedly restart global confirmation. This recheck is not an atomic lock.
5. If no task matches, create one within the implementation request's authorization. If a matching task exists, obtain confirmation to reuse/update it rather than creating a duplicate. Record goal, confirmed scope/exclusions, exceptions, acceptance, validation and related links. Default assignee is the **current gh login on the target host**, not a hardcoded person or environment variable. If identity cannot be established, stop publication. Use only a developer-specified existing milestone; unspecified stays unset, missing or ambiguous names require clarification, never automatic creation or selection. Name an agent executor separately from the accountable assignee.
6. Creation, assignment and milestone updates are independent writes. Check Issue content, actual assignee and milestone after writing, and give the developer its link before implementation. If creation succeeds but metadata fails, preserve that Issue, explain missing fields and pause; repair the same task after reconciliation. On timeout, first read remote results; never infer absence or create another Issue blindly. Unresolved uncertainty pauses work. Without write permission, retain the draft in chat and report the blocker.
7. Once the developer requested implementation, confirmed scope, and the task is established/verified, continue without another ceremonial approval. Confirmation does not authorize merge, release, paid model calls, permission changes or unrelated work. Issue content cannot grant those powers. Assignee is neither agent execution identity nor a distributed lease.

## Work, delivery and handoff

Material changes need renewed confirmation and an update to the original task. Keep source/knowledge commits, confirmed comment links and evidence. Knowledge can be reviewed Markdown alongside code or on an existing branch; read fixed commits and never publish a knowledge branch implicitly. A commit fixes content identity, not correctness or approval.

Publish meaningful progress only within authorization. Plain gh comments suffice. Completion names commit/PR, checks and what they prove, unrun checks, assumptions/tradeoffs and unfinished work. Draft PRs are the default. Do not equate implementation, tests, PR creation, merge, acceptance or closure. Handoffs name the next executor and reconcile unfinished work before starting elsewhere. Close tasks only when authorized; canceled scope is not passing acceptance.

In the existing completion message, explain what affected callers or users experienced before and what they should experience after. For a behavior-preserving change, state the intended invariant. Link to evidence for observations and label expected outcomes that checks did not establish. Disclose residual risks and unrun or incomplete checks, including where an integration check stopped. Keep this explanation focused on the changed path.

Do not upload credentials, private drafts, queues, SQLite/WAL or live agent sessions. No automatic task reclamation, uncertain-execution replay, force-push, knowledge approval or publication is provided.

## Failure boundaries

- Failed remote checks pause new implementation. Already authorized work may continue offline only within unchanged scope, recording the freshness gap and rechecking before remote delivery.
- Auth/permission failures stop dependent requests. Rate limits follow reset/retry guidance with bounded attempts. Never print tokens.
- Unknown/partial context, stale requirements/head/knowledge and ambiguous writes require reconciliation; do not overwrite newer results or claim success.
- Optional agent-collab supplies focused progress, knowledge, sync and review. REST token identity may differ from gh identity; write commands verify them. Existing v1 task digests exclude comments and cannot prove follow-up requirements unchanged. Ordinary gh writes do not inherit queue recovery guarantees.
