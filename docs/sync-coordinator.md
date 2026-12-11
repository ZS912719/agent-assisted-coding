# Synchronization coordinator (`ak-sync`)

> Current executable: [agent-collab](optional-tools.md). Legacy command examples below are historical and are not supported entry points. Retained data/algorithm policies still apply; use the current guide for invocation.

This is an optional CLI, not a base Skill prerequisite or an MCP server. Ordinary gh comments can be published without it; opt in when durable queued progress and remote reconciliation are needed. See [utility selection and installation](optional-tools.md). This pass retains existing v1 queues, receipts, approvals and reconciliation policies under `agent-collab`.

The `sync-coordinator` subpackage (`packages/sync-coordinator`, distribution `agent-knowledge-sync`) decouples local execution facts (`local-execution`) from remote GitHub projection (`github-collaboration`) so GitHub outages delay publication without canceling authorized local work or replaying uncertain executions.

Authoritative contracts are defined in [the two-plugin architecture specification](two-plugin-architecture.md) and [Decision 0002](decisions/0002-two-plugin-architecture.md).

---

## 1. Architecture and unidirectional dependency boundary

- `sync-coordinator` reads v1 `execution-receipt` JSON files exported by `ak-local receipts export` (read-only) and invokes process-free `ProgressService` / `GitHubAPI` methods.
- `sync-coordinator` **forbids** importing `agent_knowledge_local`, `subprocess`, `sqlite3`, `adapters`, `scheduler`, `coordinator`, `mailbox`, or `remote`. It never starts, cancels, or replays local agents.

---

## 2. Operational policies resolved in Issue #12

1. **Pending-state durability & monotonic causal ordering**: `SyncQueueStore` persists `synchronization-receipt` (`1.0`) and `knowledge-proposal` (`1.0`) queue records under `--sync-dir` (`items/<sync_id>.json`, `proposals/<proposal_id>.json`) using temp-file write + `flush()` + `os.fsync()` + `os.replace()`. Each queued synchronization record is assigned a strictly monotonic integer `sequence` (`sequence.json`), and `list_records()` orders items by `(sequence, created_at, sync_id)` rather than random UUID sort order.
2. **Bounded retry & backoff**: Transient `unavailable_offline`, `rate_limited`, and failed `reconciling` read attempts all honor `next_retry_at` backoff (`[30, 60, 120, 300, 600]` seconds) and increment `attempt_count` up to `max_attempts = 10`, after which the item escalates to `ambiguous_remote` with `requires_human_action: true`.
3. **Target repository binding**: Both publication and reconciliation verify `intended_target.repository` matches the configured `ProgressService.repository` before issuing any GitHub API call; mismatches park immediately as `conflict_stale_revision` (`requires_human_action: true`).
4. **Coalescing rules**: New `progress_intent` (`todo`, `in_progress`, `blocked`) entries supersede strictly older `pending_sync` or `unavailable_offline` `progress_intent` entries for the same `(repository, issue_number)` via `superseded_by`, and `ingest_handoff_dir()` likewise supersedes strictly older pending/offline `progress_intent` entries for the same Issue when an `execution_receipt` arrives. Coalescing **never** supersedes `reconciling` items or `execution_receipt` records.
5. **Uncertain-write & confirmed-absent policy**:
   - Post-write timeouts/5xx errors transition the sync record to `sync_status: "reconciling"`.
   - On reconnect, `ak-sync run` / `ak-sync reconcile` automatically performs read-only `inspect_remote_progress(issue)` matching `operation_id`, `payload_digest`, and `task_digest`.
   - Exact remote match -> `confirmed_remote` with `remote_evidence` and **zero duplicate writes**.
   - Confirmed absent on remote -> parks safely as `ambiguous_remote` (`requires_human_action: true`, note `confirmed_absent_requires_human_reconfirmation`) unless an operator explicitly enables `--allow-repost-confirmed-absent` or calls `ak-sync resolve ... --decision authorize_repost`.
6. **Auth vs. transient outage**: HTTP 401/403 (non-rate-limit) transitions to `auth_or_permission_denied` (`requires_human_action: true`) and stops automatic retries.
7. **Stale revision, remote conflict & uncertain execution locks**:
   - Before publishing, `sync-coordinator` runs read-only `inspect_remote_progress(issue)`; any remote Issue `task_digest` change, PR head SHA drift, or newer/external own-author progress comment refuses overwriting remote state and transitions to `conflict_stale_revision` (`requires_human_action: true`).
   - `_is_known_earlier_confirmed()` requires strict causal precedence (`other.sequence < record.sequence`, or strict `other.created_at < record.created_at` only for legacy records without sequence numbers — never `<=`) and explicitly forbids a `progress_intent` from ever overwriting a confirmed `execution_receipt`, preventing same-second timestamp ties or random `sync_id` ordering from regressing a completion back to `in_progress`.
   - Any ingested `uncertain_execution` receipt is marked `requires_human_action: true` and `ak-sync resolve --decision authorize_repost` refuses it; local human reconciliation in `ak-local` is mandatory first.

---

## 3. Usage

```powershell
ak-sync --sync-dir .local/sync --repo OWNER/REPO ingest --handoff-dir .local/handoff
ak-sync --sync-dir .local/sync --repo OWNER/REPO enqueue-intent --input examples/sync-progress-intent.json
ak-sync --sync-dir .local/sync --repo OWNER/REPO --allow-writes run
ak-sync --sync-dir .local/sync --repo OWNER/REPO status
ak-sync --sync-dir .local/sync --repo OWNER/REPO resolve <sync_id> --decision acknowledge_remote --note "Verified comment" --actor OWNER
```

---

## 4. Validation summary

For identical content with a different operation ID, `report_progress` returns a rejection without writing. The coordinator persists `sync_status: "rejected_duplicate"`, records only verified `payload_digest` and `target_number` matches plus the existing remote operation ID in the record note, and returns the item under `rejected_duplicate` in the run summary. This is terminal, requires no human action, and is skipped on subsequent runs and after restart. A same-operation retry remains eligible for exact remote confirmation. Repository, freshness, own-author, ambiguity and stale-result checks still run first.

Consumers of synchronization receipts must recognize the additional `rejected_duplicate` enum value; older validators reject it. This outcome does not change the underlying execution receipt or prove that the rejected operation was published.

### What this proves
- Static AST inspection verifies zero `agent_knowledge_local`, `subprocess`, or `sqlite3` imports across `packages/sync-coordinator/`.
- Outage/fault-injection tests verify local execution completes offline, accepted-write timeouts reconcile via automatic GET with zero duplicate writes, confirmed-absent and ambiguous states require human action by default, stale Issue/PR revisions block overwrites, monotonic `sequence` + strict causal checks + receipt superseding prevent same-second `progress_intent` overwrite regardless of `sync_id` sort order, 401/403 stops retries, `uncertain_execution` cannot be auto-synced, and `progress_intent` coalescing works safely.

### What this does NOT prove
- Injected outage tests do not prove arbitrary power-loss filesystem durability on every storage medium, exactly-once remote semantics, or live GitHub rate-limit behavior across multi-account runs.
