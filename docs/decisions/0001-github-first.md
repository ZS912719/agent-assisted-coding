# GitHub-first collaboration

> Current interface decision: [Decision 0003](0003-skill-first-collaboration.md). Earlier CLI/MCP architecture below is historical; those public interfaces have been removed.

Status: implemented locally; delivery and live acceptance are tracked in issues #1–#4.

## Context

Independent devices need shared tasks and durable context without an always-on workstation.
The existing local scheduler and read-only HTTPS endpoint do not provide distributed execution.

## Decision

GitHub Issues own requirements, accountable people, and progress. PRs own delivery and review.
Repository Markdown owns shared architecture, capability references, and durable decisions.
Each device uses a lightweight MCP adapter or the same logic through a CLI. Overlap analysis runs
on demand directly against the official DeepSeek API from Python; model findings are advisory and
evidence-based.

Assign one explicit executor per task. Record worker/device identity separately from GitHub
assignees. Transfer execution explicitly after inspecting unfinished work. Issue fields and
comments are not atomic leases. Do not automatically reclaim stale work.

## Consequences

Devices can operate without a central knowledge host. GitHub authentication and connectivity
are required for shared task access. Local receipts are private, not a second shared task store.
Existing knowledge approval, mailboxes and schedulers remain separate compatible modes.
Distributed worker competition and automatic failover require a future shared lease authority.

For subsequent decisions, create a short numbered Markdown record with context, decision,
consequences, and links to the issue/PR and superseded decisions.
