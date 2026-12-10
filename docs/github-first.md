# GitHub-first collaboration

Use [the collaboration Skill](../skills/github-agent-collab/SKILL.md) with gh and Git as the default. [Decision 0003](decisions/0003-skill-first-collaboration.md) supersedes the requirement to install/connect MCP for ordinary task collaboration. [Decision 0001](decisions/0001-github-first.md) still defines authority. Older [two-plugin contracts](two-plugin-architecture.md) describe retained optional interfaces; local execution now lives in the external repository.

## Setup and authority

Follow the [read-only onboarding prompt](prompts/github-onboarding.md), then the Skill's [command reference](../skills/github-agent-collab/references/commands.md). GitHub Issues own confirmed requirements, PRs own delivery, and reviewed Markdown owns durable context. No Python/npm installation, MCP server or dedicated knowledge branch is required for basic use.

Before writing code, inspect remote changes, the full Issue/comments, related Issues/PRs and actual implementation/tests. If no task matches, create a single-responsibility Issue only within the user's authorization. Use the Team task form; include goal, acceptance criteria, scope/exclusions, validation and one explicitly allocated executor. Assignees name accountable people and do not provide distributed leases or execution authority.

Record source and selected knowledge commits. Markdown can live alongside code or on an existing knowledge branch; never silently create/publish a branch or synchronize private drafts, credentials, SQLite/WAL or live agent sessions. Read fixed commits with Git; optional manifest checks do not establish knowledge correctness.

## Changes, delivery and handoff

Re-read requirements and all comments before delivery or handoff. Confirm changes affecting scope, acceptance or executor; record the approved requirements explicitly. The optional CLI's task digest excludes comments, so it cannot establish that follow-up requirements were unchanged.

Publish meaningful progress and blockers when authorized. Plain gh comments are sufficient. Completion names commit/PR, validation results and limits, assumptions and unfinished work. A handoff names the next executor and reconciles work before they start. A PR does not imply a merge, acceptance or Issue closure. Model overlap checks are optional and advisory.

## Failure policy

Failed remote reads pause new implementation; already authorized work may continue offline within unchanged scope with its freshness gap recorded. Auth errors stop dependent requests; rate limits follow GitHub retry guidance. An uncertain write requires remote read-back before any replay. Stale requirements/head/context or ambiguous effects require reconciliation, not silent overwrite. Never replay uncertain agent execution. See the Skill for operational detail.

## Optional tools and compatibility

Install only the selected utility via [optional tools](optional-tools.md). `ak-github` retains seven read methods and an eighth `report_progress` with explicit write opt-in, over CLI or MCP. `ak-sync` supplies a single-operator private queue; the [collaboration API](github-collaboration.md) and [sync guide](sync-coordinator.md) retain their error/idempotency contracts. Existing `ak github` and imports remain available; CI still uses the legacy wrapper internally. No compatibility code or user data is removed in this pass.

The [optional MCP onboarding prompt](prompts/github-mcp-onboarding.md) is only for requested MCP setup. [Overlap review](overlap-review.md) and [Actions](github-actions.md) remain independent, explicitly selected features. Task/PR review must name exact revisions; a model report is not validation or merge authority.

## Acceptance status

Historical [Issue #14](https://github.com/ZS912719/github-agent-collab/issues/14) was closed as not planned by user direction, not passed. Physical two-device/account evidence is still unrun and a future replacement task has not been created. The [historical matrix](two-plugin-acceptance.md) remains available. Nested knowledge index repair [#20](https://github.com/ZS912719/github-agent-collab/issues/20) remains separate.
