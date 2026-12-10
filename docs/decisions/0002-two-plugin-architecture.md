# Two-plugin architecture and handoff contracts

> Current interface decision: [Decision 0003](0003-skill-first-collaboration.md). Earlier CLI/MCP architecture below is historical; those public interfaces have been removed.

Status: accepted architecture contract for Issue #9; extraction, offline synchronization, knowledge-branch sharing, and acceptance verification are tracked separately in Issues #10–#14. Extends [Decision 0001](0001-github-first.md).

## Context

Devices collaborating through GitHub Issues, PRs, and versioned Markdown need two distinct runtime capabilities with incompatible risk profiles:

1. **Local execution**: starting foreground or code-writing agents, managing local SQLite mailboxes, and continuing already authorized local work even when GitHub is unreachable.
2. **GitHub collaboration**: reading/updating Issues and PRs and retrieving shared cross-device knowledge without ever gaining local process-control authority.

Keeping both in a single monolithic package with shared helpers makes process isolation hard to audit and risks coupling local work progress to GitHub availability.

## Decision

Split the repository along explicit package, entry-point, and contract boundaries defined in [the two-plugin architecture specification](../two-plugin-architecture.md):

1. **Repository subpackages and minimal shared surface**: Extract four independent subpackages — `shared-contracts`, `local-execution`, `github-collaboration`, and `sync-coordinator` — each declaring independent dependencies for on-demand installation. `shared-contracts` contains only pure versioned contract schemas/validators, error types, canonical digest helpers, and the storage/process-free stdio MCP JSON-RPC framing layer (`serve_client`). It strictly forbids `subprocess`, OS process control, SQLite, and network clients.
2. **Local execution ownership**: `local-execution` is the sole owner of code-writing agents (only under explicit task, workspace, role, and permission authorization), local mailboxes, foreground provider adapters, execution receipts, and human reconciliation of uncertain runs. Legacy local knowledge approval/publication (`service.py`, `knowledge.py`) and the separate read-only HTTPS endpoint (`remote.py`) remain in `local-execution` as a compatibility mode alongside the future dedicated knowledge branch (#13); retiring `remote.py` is deferred to a separate Issue.
3. **Zero-process-control collaboration**: `github-collaboration` owns authenticated GitHub Issue/PR operations, explicit opt-in progress writes, and process-free shared-knowledge retrieval. It must never directly or transitively start, attach to, signal, terminate, or supervise local processes (no shell, Git CLI subprocess, local runner, or shared process helper), and must not auto-install or auto-start `local-execution`.
4. **Decoupled outage and reconciliation coordinator**: `sync-coordinator` is a separate third component that reads `local-execution` handoff receipts unidirectionally and calls `github-collaboration` APIs unidirectionally. A GitHub outage never cancels already authorized local work. On reconnect, `sync-coordinator` automatically reads remote GitHub state to reconcile uncertain writes; confirmed writes are acknowledged without replay, while ambiguous remote state and any `uncertain_execution` are handed to a human without automatic agent replay or reassignment.
5. **Versioned v1 handoff contracts**: `execution-request`, `execution-receipt`, `synchronization-receipt`, and `knowledge-reference` (`1.0`) define storage- and wire-agnostic logical schemas separating `accountable_github_user` (GitHub assignee), `executor` (`worker_id`/`device_id`, non-atomic), local execution facts, and GitHub synchronization status.
6. **Entry-point compatibility and deprecation**: Introduce independent CLI/MCP entry points (`ak-local`, `ak-github`, `ak-sync`, and independent MCP servers) and mark merged legacy entry points (`ak`, `ak-coordinate`, `ak-schedule`, `ak-overlap`, legacy `ak github`) as `deprecated` under a phased removal policy finalized in #10/#11. Existing `.local/` SQLite databases, mailbox runs, and unfinished-work evidence stay read-only compatible and require explicit human-invoked migration.
7. **Preserved review/CI boundary**: Direct DeepSeek API overlap review (`overlap.py`, `github_ci.py`, `deepseek-flash`) remains an independent review/CI concern outside `github-collaboration`.

## Consequences

- A collaboration-only installation provisions no SQLite database, scheduler, or process-control dependency, and requires zero local Git checkouts.
- Existing `agent_knowledge/github_tasks.py` (`git()`, `revision()`, `context_snapshot()` via `subprocess.run`) and `overlap.py`'s import of `github_tasks.git` violate the zero-process-control boundary and must be decoupled in #11.
- Unresolved operational choices — exact deprecation removal versions, sync-queue persistence/backoff/confirmed-absent mutation rules, dedicated knowledge-branch naming/conflict/review gates, and supported client adapters/human-reconciliation UI — stay explicitly open for Issues #10–#14.

Related: Issues #9, #10, #11, #12, #13, #14; [Decision 0001](0001-github-first.md); [Two-plugin architecture](../two-plugin-architecture.md).
