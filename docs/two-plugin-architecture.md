# Two-plugin architecture and handoff contracts

> Historical architecture/acceptance record. The current default is [Skill + gh/Git](github-first.md), with focused optional utilities and removed legacy CLI/MCP. Issue #14 was closed as not planned by user direction, not accepted; real physical two-device/account evidence remains unrun and a replacement task awaits separate creation. Older statements below describe their recorded revision.

This document defines the architecture contract for splitting the repository into independently enableable MCP plugins and a decoupled synchronization coordinator. It fulfills Issue #9 and governs downstream implementation in Issues #10–#14.

Authoritative decisions are recorded in [Decision 0001](decisions/0001-github-first.md) and [Decision 0002](decisions/0002-two-plugin-architecture.md).

> [!IMPORTANT]
> **Contract-only scope (Issue #9)**: This specification defines logical package boundaries, dependency rules, and versioned `1.0` handoff contracts. It does not implement runtime code extraction, migrate existing `.local/` databases, alter local MCP client profiles, create or push a knowledge branch, replace the Direct DeepSeek API overlap review backend, or retire [the read-only HTTPS discovery endpoint](two-device-test.md).

---

## 1. Repository subpackage topology and compatibility

The repository splits into four independent Python subpackages with separate dependency declarations so each component can be installed and enabled on demand, alongside an independent review/CI boundary:

| Subpackage / boundary | Role | Independent CLI / MCP entry points | Install prerequisites |
| --- | --- | --- | --- |
| `shared-contracts` | Pure v1 contract schemas, validators, error types, canonical digests, and process/storage-free stdio MCP JSON-RPC framing (`serve_client`) | Library only (no standalone daemon) | Python 3.12+ standard library only |
| `local-execution` | Sole owner of code-writing agents, local mailboxes, scheduler, foreground provider adapters, execution receipts, and legacy local knowledge mode | `ak-local` CLI and local-execution stdio MCP server (plus legacy `remote.py` compatibility) | Python 3.12+, Git (for local workspaces/legacy knowledge repos), optional `psycopg` |
| `github-collaboration` | Process-free GitHub Issue/PR reads, explicit opt-in progress writes, and process-free shared-knowledge retrieval/references | `ak-github` CLI and collaboration stdio MCP server | Python 3.12+ standard library only (`GH_TOKEN` / `GITHUB_TOKEN` at runtime) |
| `sync-coordinator` | Decoupled third component bridging `local-execution` handoff receipts to `github-collaboration` APIs during and after outages | `ak-sync` CLI (and optional operator status view) | Python 3.12+ + `shared-contracts` + read access to `local-execution` receipt boundary + `github-collaboration` API |
| Review / CI (separate) | Direct DeepSeek API PR/task feature-overlap analysis (`overlap.py`, `overlap_report.py`, `github_ci.py`) | `ak-overlap`, GitHub Actions workflows | Python 3.12+, `DEEPSEEK_API_KEY`, explicit CI/local Git snapshots |

### Entry-point compatibility and deprecation policy

- **Independent new entry points**: Extracted plugins expose `ak-local`, `ak-github`, and `ak-sync` with separate stdio MCP server entry points so hosts can enable either plugin independently.
- **Deprecated merged legacy entry points**: Existing entry points (`ak`, `ak-coordinate`, `ak-schedule`, `ak-overlap`, and legacy merged `ak github`) are marked `deprecated` under a phased removal policy whose exact deprecation window and removal version are governed by Issues #10 and #11.
- **Legacy state compatibility**: Existing `.local/` SQLite databases, mailbox runs, team records, and unfinished-work evidence remain **read-only compatible** across the transition. No installation or startup step may silently delete, overwrite, auto-migrate, or auto-restart active or unfinished legacy runs. Any migration to extracted layouts requires an explicit human-invoked command and prior inspection.

---

## 2. Responsibility and capability matrix

Every operation in the system has one declared owner. No secondary component may act as a hidden fallback for another owner's restricted capability.

| Capability | Sole owner | Explicit non-owners & restrictions |
| --- | --- | --- |
| Start, supervise, cancel, or timeout local code-writing agents | `local-execution` | `github-collaboration` and `sync-coordinator` never start or control agents; Issue reading or GitHub assignee selection never grants execution |
| Local SQLite mailboxes, foreground provider adapters, scheduler locks | `local-execution` | `github-collaboration` never provisions SQLite, mailboxes, or scheduler locks |
| Execution receipts & parking `uncertain_execution` for human reconciliation | `local-execution` | Neither `sync-coordinator` nor `github-collaboration` may replay, reassign, or convert an uncertain run to success |
| Legacy local knowledge approval/publication (`service.py`, `knowledge.py`) | `local-execution` (legacy/compat mode) | Coexists with #13 dedicated knowledge branch; not uploaded implicitly to GitHub |
| Legacy read-only HTTPS discovery endpoint (`remote.py`) | `local-execution` (legacy/compat mode) | Separate undecided retirement scope; not part of `github-collaboration` |
| Authenticated GitHub Issue/PR read & opt-in progress/summary write | `github-collaboration` | Never invokes local shells, Git CLI, or agent adapters |
| Process-free shared-knowledge retrieval & commit-bound references (#13) | `github-collaboration` | Uses GitHub API operations; no local Git checkout, SQLite path, or online workstation required |
| Outage queueing, reconnect reads, and remote-state reconciliation (#12) | `sync-coordinator` | Unidirectional consumer of local handoff receipts and `github-collaboration` API; never triggers agent replay |
| Human escalation for `uncertain_execution` or `ambiguous_remote` | Human operator (surfaced by `local-execution` / `sync-coordinator`) | Never auto-resolved or silently overwritten by stale updates |
| Direct DeepSeek API feature-overlap review & Actions publisher | Review / CI (`overlap.py`, `github_ci.py`) | Separate from `github-collaboration` runtime; preserves `deepseek-flash` backend |
| Versioned schemas, validators, errors, digests, stdio MCP framing (`serve_client`) | `shared-contracts` | Pure in-memory/stdio logic only; zero process, SQLite, or network side effects |

---

## 3. Dependency direction and process-control isolation

### Dependency graph

```mermaid
flowchart LR
    SC["shared-contracts<br/>(schemas, errors, digests, stdio MCP framing)"]

    LE["local-execution<br/>(agents, mailboxes, scheduler, legacy knowledge & remote.py)"]
    SYNC["sync-coordinator<br/>(offline receipt queue, reconnect & reconciliation)"]
    GC["github-collaboration<br/>(GitHub Issues/PRs & process-free knowledge refs)"]
    REV["Review / CI (separate)<br/>(overlap.py, github_ci.py, DeepSeek API)"]

    LE --> SC
    GC --> SC
    SYNC --> SC
    SYNC -->|"reads handoff receipts"| LE
    SYNC -->|"calls process-free APIs"| GC
    REV -->|"snapshots & DeepSeek API"| SC
```

Key architectural invariants:
- `local-execution` and `github-collaboration` have **no dependency edge in either direction**.
- `sync-coordinator` depends unidirectionally on `local-execution`'s receipt handoff boundary (read-only consumption of execution/sync handoff records, never process control) and unidirectionally on `github-collaboration`'s API surface.
- `github-collaboration` never imports, invokes, auto-installs, or auto-starts `local-execution` or `sync-coordinator`.

### Allowed vs. forbidden dependencies by subpackage

| Subpackage | Allowed dependencies | Explicitly forbidden dependencies & APIs |
| --- | --- | --- |
| `shared-contracts` | Python stdlib (`dataclasses`, `typing`, `json`, `hashlib`, `re`, `sys`, `datetime`) | `subprocess`, `os.system`, `os.popen`, `os.spawn*`, `os.fork`, `pty`, `multiprocessing`, `ctypes` process APIs, child `signal` control, `sqlite3`, `urllib`/`http`, `adapters`, `scheduler`, `coordinator`, `mailbox`, `remote`, `overlap` |
| `github-collaboration` | `shared-contracts`, Python stdlib HTTPS/JSON (`urllib`, `json`, `os.environ` read of `GH_TOKEN`/`GITHUB_TOKEN` only, `pathlib` for non-sensitive optional reference/cache if approved in #11) | `subprocess`, `os.system`, `os.popen`, `os.spawn*`, `os.fork`, `pty`, `multiprocessing`, child `signal` control, `git` CLI invocation, `sqlite3`, `adapters`, `scheduler`, `coordinator`, `mailbox`, `remote`, `overlap`, `host` |
| `sync-coordinator` | `shared-contracts`, `github-collaboration` client API, read/ack interface for `local-execution` handoff receipts | Direct agent launch/termination (`adapters`, `coordinator`, `scheduler` process loops), automatic agent replay, modifying `local-execution` agent leases |
| `local-execution` | `shared-contracts`, Python stdlib (`subprocess`, `sqlite3`, `signal`, `ctypes`), optional `psycopg`, legacy `service`/`knowledge`/`remote` | Direct `github-collaboration` credentials/HTTP transport inside execution loops (GitHub availability must never gate already authorized local execution) |

### Current codebase boundary audit (migration targets for #11)

Inspecting the baseline at commit `2567058`:
- `agent_knowledge/github_tasks.py` currently imports `subprocess` and runs `git` CLI commands inside `git()`, `revision()`, and `context_snapshot()`. Under this contract, `github-collaboration` **must not** retain `subprocess.run(["git", ...])`. Issue #11 must relocate local Git snapshot helpers to an explicitly local/CI module and replace shared-knowledge/context retrieval in `github-collaboration` with process-free GitHub API operations.
- `agent_knowledge/overlap.py` currently imports `git` and `revision` from `github_tasks.py`. Separating local Git helpers from `github-collaboration` prevents `overlap.py` from coupling review snapshot logic to the collaboration package.
- `agent_knowledge/mcp.py` (`serve_client`) already imports only `json` and `sys`, making it suitable to move cleanly into `shared-contracts`.

---

## 4. Handoff and outage reconciliation flow

```mermaid
sequenceDiagram
    participant H as Human / Accountable Owner
    participant LE as local-execution (ak-local)
    participant SYNC as sync-coordinator (ak-sync)
    participant GC as github-collaboration (ak-github)
    participant GH as GitHub Issues / PRs / Knowledge Branch

    H->>GC: Assign Issue & record explicit executor (worker_id, device_id)
    H->>LE: Grant explicit local task/workspace/role/permission boundary
    LE->>LE: Run authorized code-writing agent -> ExecutionReceipt (v1)

    alt GitHub reachable
        SYNC->>LE: Read pending ExecutionReceipt
        SYNC->>GC: Publish summary / PR link (opt-in writes)
        GC->>GH: GitHub API write
        alt Write accepted or timeout (uncertain write)
            GH-->>GC: Timeout / network error
            GC-->>SYNC: SyncReceipt (reconciling / unavailable_offline)
            Note over LE,SYNC: Local execution is NOT canceled or replayed
        end
    else GitHub outage during authorized work
        Note over LE: Local execution continues & persists ExecutionReceipt locally
        SYNC-->>SYNC: Record SyncReceipt (pending_sync / unavailable_offline)
    end

    Note over SYNC,GH: Connectivity returns
    SYNC->>GC: Automatic remote-state read (match task, op_id, content, revision)
    GC->>GH: GET comments / Issue / PR state
    alt Remote effect confirmed
        SYNC-->>SYNC: Update SyncReceipt -> confirmed_remote (no duplicate write)
    else Remote state still ambiguous
        SYNC-->>H: Update SyncReceipt -> ambiguous_remote (human reconciliation)
    else Local execution outcome was uncertain_execution
        LE-->>H: Park execution -> requires_human_reconciliation (never replay)
    end
```

---

## 5. Versioned handoff contracts (`1.0`)

> [!NOTE]
> **Storage- and wire-format neutrality**: All four contracts below define logical schema `version: "1.0"` with required fields, invariants, and state transitions. The JSON payloads are **illustrative only** and do not mandate SQLite tables, file layouts, IPC transports, or network wire formats; storage durability and transport details remain governed by #10–#13.

### Shared identity and authority invariants

1. **Accountable person vs. execution worker**: `accountable_github_user` identifies the GitHub Issue assignee (accountable human). `executor` identifies `worker_id` and `device_id` (non-sensitive identifiers without local filesystem paths or credentials). Neither field creates a distributed atomic lease.
2. **Authorization separation**: Reading a GitHub Issue or seeing `accountable_github_user` / `executor` does **not** authorize `local-execution` to launch a code-writing agent. `local-execution` requires an explicit local `execution-request` within approved workspace, role, and permission bounds.
3. **Fact vs. projection separation**: `ExecutionReceipt` records immutable local execution facts. `SynchronizationReceipt` records remote GitHub projection state. A GitHub outage, HTTP failure, or `conflict_stale_revision` never alters `ExecutionReceipt.status` and never authorizes re-executing an `uncertain_execution`.

---

### 5.1 `execution-request` (`1.0`)

Issued locally by an authorized operator/workflow to permit `local-execution` to run an agent for a task.

| Field | Type / constraint | Required | Semantics |
| --- | --- | --- | --- |
| `contract_type` | Literal `"execution-request"` | Yes | Discriminator |
| `contract_version` | Literal `"1.0"` | Yes | Schema version |
| `request_id` | Non-empty string (UUID/opaque ID) | Yes | Unique idempotency key for this authorization |
| `task_ref` | Object (`repository`, `issue_number`, `issue_updated_at`, `task_digest`) | Yes | Binds the GitHub Issue revision reviewed at authorization time |
| `accountable_github_user` | String | Yes | GitHub login of accountable owner |
| `executor` | Object (`worker_id`, `device_id`) | Yes | Explicit local executor identity; no local paths or secrets |
| `workspace_boundary` | Object (`workspace_scope`, `base_commit`, `allowed_paths`, `write_mode`) | Yes | Explicit code-writing boundary (`read_only` or `scoped_write`) |
| `permission_boundary` | Object (`role`, `client_kind`, `approval_mode`, `network_required_for_local_run`) | Yes | Explicit grant; `network_required_for_local_run` defaults to `false` for GitHub |
| `knowledge_ref` | `knowledge-reference` (`1.0`) or `null` | No | Optional pinned shared-knowledge snapshot bound to this run |
| `authorized_at` | ISO-8601 UTC timestamp | Yes | Time local grant was created |

Illustrative `execution-request` (`1.0`) payload:

```json
{
  "contract_type": "execution-request",
  "contract_version": "1.0",
  "request_id": "req-20261204-0001",
  "task_ref": {
    "repository": "ZS912719/agent-knowledge-management",
    "issue_number": 10,
    "issue_updated_at": "2026-12-04T15:00:00Z",
    "task_digest": "sha256:9f2c...a1b0"
  },
  "accountable_github_user": "ZS912719",
  "executor": {
    "worker_id": "local-author-1",
    "device_id": "workstation-primary"
  },
  "workspace_boundary": {
    "workspace_scope": "repo-branch:feat/local-plugin",
    "base_commit": "256705817dd790796813c90255dfcab117953549",
    "allowed_paths": ["agent_knowledge/", "tests/"],
    "write_mode": "scoped_write"
  },
  "permission_boundary": {
    "role": "author",
    "client_kind": "codex",
    "approval_mode": "explicit_operator_grant",
    "network_required_for_local_run": false
  },
  "knowledge_ref": null,
  "authorized_at": "2026-12-04T16:20:00Z"
}
```

---

### 5.2 `execution-receipt` (`1.0`)

Emitted by `local-execution` as the authoritative record of a local agent attempt. `sync-coordinator` consumes this receipt read-only to construct GitHub updates.

| Field | Type / constraint | Required | Semantics |
| --- | --- | --- | --- |
| `contract_type` | Literal `"execution-receipt"` | Yes | Discriminator |
| `contract_version` | Literal `"1.0"` | Yes | Schema version |
| `receipt_id` | Non-empty string | Yes | Unique immutable receipt ID |
| `request_id` | String | Yes | Links back to `execution-request.request_id` |
| `task_ref` | Object (`repository`, `issue_number`, `task_digest`) | Yes | Target GitHub task binding |
| `executor` | Object (`worker_id`, `device_id`) | Yes | Executor that ran locally |
| `status` | Enum: `completed` \| `failed` \| `canceled` \| `uncertain_execution` | Yes | Local execution outcome only; independent of GitHub sync |
| `requires_human_reconciliation` | Boolean | Yes | **Must be `true`** whenever `status == "uncertain_execution"` |
| `replay_permitted` | Boolean | Yes | **Must be `false`** when `status == "uncertain_execution"` or `completed` |
| `artifacts` | Array of `{kind, ref, sha256, byte_length}` | Yes | Commit SHAs, patch/bundle refs, or structured summaries (no raw secrets/private paths) |
| `knowledge_ref_used` | `knowledge-reference` (`1.0`) or `null` | No | Exact immutable knowledge revision read by the execution |
| `summary` | Bounded string (`<= 4000` chars) | Yes | Human-readable stage outcome |
| `finished_at` | ISO-8601 UTC timestamp | Yes | Completion/termination timestamp |

Invariants:
- If `status == "uncertain_execution"`, `requires_human_reconciliation` MUST be `true` and `replay_permitted` MUST be `false`.
- A `completed` receipt remains `completed` locally even if GitHub is unreachable or rejects a later synchronization write.

Illustrative `execution-receipt` (`1.0`) payload:

```json
{
  "contract_type": "execution-receipt",
  "contract_version": "1.0",
  "receipt_id": "exec-20261204-0001",
  "request_id": "req-20261204-0001",
  "task_ref": {
    "repository": "ZS912719/agent-knowledge-management",
    "issue_number": 10,
    "task_digest": "sha256:9f2c...a1b0"
  },
  "executor": {
    "worker_id": "local-author-1",
    "device_id": "workstation-primary"
  },
  "status": "completed",
  "requires_human_reconciliation": false,
  "replay_permitted": false,
  "artifacts": [
    {
      "kind": "candidate_commit",
      "ref": "commit:abc1234",
      "sha256": "sha256:4e10...88d2",
      "byte_length": 4096
    }
  ],
  "knowledge_ref_used": null,
  "summary": "Implemented local execution boundary checks; awaiting GitHub sync.",
  "finished_at": "2026-12-04T16:35:00Z"
}
```

---

### 5.3 `synchronization-receipt` (`1.0`)

Maintained by `sync-coordinator` to track projection of either a completed/uncertain local `execution-receipt` or an authorized in-flight `progress_intent` onto GitHub via `github-collaboration`.

| Field | Type / constraint | Required | Semantics |
| --- | --- | --- | --- |
| `contract_type` | Literal `"synchronization-receipt"` | Yes | Discriminator |
| `contract_version` | Literal `"1.0"` | Yes | Schema version |
| `sync_id` | Non-empty string | Yes | Unique sync operation ID |
| `source_kind` | Enum: `"execution_receipt"` \| `"progress_intent"` | Yes | Distinguishes post-execution outcome sync from pre-receipt in-flight progress intent |
| `execution_receipt_id` | String or `null` | Conditional | Required non-null reference to `execution-receipt.receipt_id` when `source_kind == "execution_receipt"`; MUST be `null` when `source_kind == "progress_intent"` |
| `request_id` | String or `null` | Conditional | Required non-null reference to `execution-request.request_id` when `source_kind == "progress_intent"`; optional (`null` or matching `execution-request.request_id`) when `source_kind == "execution_receipt"` |
| `operation_id` | String | Yes | Idempotency marker embedded/matched in remote summary reconciliation |
| `intended_target` | Object (`repository`, `target_kind`, `target_number`, `expected_task_digest`, `expected_candidate_ref`) | Yes | Prevents stale writes against superseded Issues/PRs; `expected_candidate_ref` is `null` until a candidate commit/PR exists |
| `intended_state` | Enum: `todo` \| `in_progress` \| `blocked` \| `in_review` \| `done` | Yes | Shared GitHub task vocabulary from [GitHub-first workflow](github-first.md) |
| `payload_digest` | SHA-256 string | Yes | Canonical digest of intended remote payload |
| `sync_status` | Enum (see table below) | Yes | Remote synchronization outcome |
| `remote_evidence` | Object (`observed_comment_id`, `observed_updated_at`, `matched_fields`) or `null` | No | Populated by automatic remote read reconciliation |
| `requires_human_action` | Boolean | Yes | `true` for `ambiguous_remote`, `conflict_stale_revision`, `auth_or_permission_denied`, or linked `uncertain_execution` |
| `last_checked_at` | ISO-8601 UTC timestamp | Yes | Timestamp of last sync or remote-read reconciliation attempt |

Conditional binding invariants:
- **`source_kind == "execution_receipt"`**: `execution_receipt_id` MUST be non-null and `request_id` (if provided) MUST match the referenced receipt's `request_id`.
- **`source_kind == "progress_intent"`**: `execution_receipt_id` MUST be `null`, `request_id` MUST reference an explicitly authorized local `execution-request`, `intended_state` MUST be a non-terminal in-flight state (`todo`, `in_progress`, or `blocked` — never `done` or result-bearing `in_review` without an `execution-receipt`), and `intended_target.expected_candidate_ref` MUST be `null` until a candidate artifact or commit exists.
- Sync failures (`unavailable_offline`, `ambiguous_remote`, `conflict_stale_revision`, `auth_or_permission_denied`) never mutate the underlying `execution-receipt` status, cancel authorized local work, or permit automatic agent replay.

`sync_status` state semantics:

| `sync_status` | Meaning & required behavior |
| --- | --- |
| `pending_sync` | Queued locally; GitHub write not yet attempted or awaiting connectivity |
| `unavailable_offline` | GitHub unreachable / transient outage; keep queued, never cancel local work |
| `reconciling` | Write outcome uncertain (e.g., timeout after POST); automatic remote GET required on reconnect |
| `confirmed_remote` | Remote read verified matching `operation_id`, task, content digest, and revision; no duplicate write |
| `rejected_duplicate` | Terminal rejection: identical content belongs to a different or absent remote operation ID; no write, no automatic retry, `requires_human_action: false`; evidence matches content and target only |
| `ambiguous_remote` | Remote read found conflicting, partial, or non-matching state; `requires_human_action: true`, stop automatic retries |
| `conflict_stale_revision` | Remote task requirements, candidate revision, or PR changed since receipt creation; `requires_human_action: true`, refuse overwrite |
| `auth_or_permission_denied` | GitHub HTTP 401/403/permission error; `requires_human_action: true`, do not treat as transient outage |

Illustrative `synchronization-receipt` (`1.0`) payload for an `execution_receipt`:

```json
{
  "contract_type": "synchronization-receipt",
  "contract_version": "1.0",
  "sync_id": "sync-20261204-0001",
  "source_kind": "execution_receipt",
  "execution_receipt_id": "exec-20261204-0001",
  "request_id": "req-20261204-0001",
  "operation_id": "op-9a7c1d2e",
  "intended_target": {
    "repository": "ZS912719/agent-knowledge-management",
    "target_kind": "issue_comment",
    "target_number": 10,
    "expected_task_digest": "sha256:9f2c...a1b0",
    "expected_candidate_ref": "commit:abc1234"
  },
  "intended_state": "in_review",
  "payload_digest": "sha256:7c31...55e9",
  "sync_status": "confirmed_remote",
  "remote_evidence": {
    "observed_comment_id": 248001122,
    "observed_updated_at": "2026-12-04T16:40:12Z",
    "matched_fields": ["operation_id", "payload_digest", "target_number"]
  },
  "requires_human_action": false,
  "last_checked_at": "2026-12-04T16:40:15Z"
}
```

Illustrative `synchronization-receipt` (`1.0`) payload for an initial in-flight `progress_intent` before an `execution-receipt` exists:

```json
{
  "contract_type": "synchronization-receipt",
  "contract_version": "1.0",
  "sync_id": "sync-20261204-0000",
  "source_kind": "progress_intent",
  "execution_receipt_id": null,
  "request_id": "req-20261204-0001",
  "operation_id": "op-4f10e8b2",
  "intended_target": {
    "repository": "ZS912719/agent-knowledge-management",
    "target_kind": "issue_comment",
    "target_number": 10,
    "expected_task_digest": "sha256:9f2c...a1b0",
    "expected_candidate_ref": null
  },
  "intended_state": "in_progress",
  "payload_digest": "sha256:2b89...19c4",
  "sync_status": "pending_sync",
  "remote_evidence": null,
  "requires_human_action": false,
  "last_checked_at": "2026-12-04T16:21:00Z"
}
```

---

### 5.4 `knowledge-reference` (`1.0`)

Represents an immutable, commit-pinned shared knowledge packet (or an explicit unresolved retrieval result) returned through `github-collaboration` without local Git subprocesses or a live workstation host.

| Field | Type / constraint | Required | Semantics |
| --- | --- | --- | --- |
| `contract_type` | Literal `"knowledge-reference"` | Yes | Discriminator |
| `contract_version` | Literal `"1.0"` | Yes | Schema version |
| `repository` | `owner/name` string | Yes | Repository hosting the dedicated knowledge branch |
| `knowledge_branch` | Configured branch name string | Yes | Symbolic branch configured for team knowledge (exact default branch name deferred to #13) |
| `knowledge_commit` | 40-char Git commit SHA or `null` | Conditional | Required non-null immutable snapshot SHA for `resolved` and `stale_reference`; `null` for `branch_missing`, `access_denied`, and `unavailable_offline` when no prior resolved commit exists |
| `context_index_path` | Relative POSIX path or `null` | Conditional | Required non-null context index document inside `knowledge_commit` for `resolved`; `null` for unresolved retrieval failures (`branch_missing`, `access_denied`, `unavailable_offline`); nullable or retained stale path for `stale_reference` |
| `retrieval_mode` | Literal `"github_api_process_free"` | Yes | Confirms retrieval used process-free GitHub APIs, not local `git` CLI |
| `documents` | Array of `{path, sha256, byte_length}` or `null` | Conditional | Required array for `resolved` (empty array only when an existing resolved index explicitly lists zero documents); `null` for `branch_missing`, `access_denied`, and `unavailable_offline`; nullable or retained stale list for `stale_reference` |
| `linked_task` | Object (`issue_number`, `pr_number`, `source_commit`) or `null` | No | Cross-reference linking Issue, PR, source code commit, and knowledge commit |
| `availability_status` | Enum: `resolved` \| `branch_missing` \| `access_denied` \| `unavailable_offline` \| `stale_reference` | Yes | Missing/offline/denied states must surface explicitly and never synthesize a 40-char SHA or empty `resolved` packet |
| `diagnostic_code` | Safe machine-readable string or `null` | Conditional | MUST be `null` when `availability_status == "resolved"`; required non-empty safe machine-readable code (no raw tokens, headers, or local filesystem paths) for all non-`resolved` states |

Conditional field matrix by `availability_status`:

| `availability_status` | `knowledge_commit` | `context_index_path` | `documents` | `diagnostic_code` |
| --- | --- | --- | --- | --- |
| `resolved` | Required (40-char SHA) | Required (relative POSIX path) | Required (array) | `null` |
| `branch_missing` | `null` | `null` | `null` | Required (non-empty string) |
| `access_denied` | `null` | `null` | `null` | Required (non-empty string) |
| `unavailable_offline` | `null` | `null` | `null` | Required (non-empty string) |
| `stale_reference` | Required (stale 40-char SHA) | Optional (`null` or stale path) | Optional (`null` or stale array) | Required (non-empty string) |

Illustrative `knowledge-reference` (`1.0`) payload (`resolved`):

```json
{
  "contract_type": "knowledge-reference",
  "contract_version": "1.0",
  "repository": "ZS912719/agent-knowledge-management",
  "knowledge_branch": "<configured-knowledge-branch>",
  "knowledge_commit": "07fc594eb6850e6c1f2c193f270b1bf975fff9a3",
  "context_index_path": "Context-Index.md",
  "retrieval_mode": "github_api_process_free",
  "documents": [
    {
      "path": "Context-Index.md",
      "sha256": "sha256:1b42...90f1",
      "byte_length": 3412
    },
    {
      "path": "topics/GitHub-First.md",
      "sha256": "sha256:88a1...4d02",
      "byte_length": 5120
    }
  ],
  "linked_task": {
    "issue_number": 10,
    "pr_number": null,
    "source_commit": "256705817dd790796813c90255dfcab117953549"
  },
  "availability_status": "resolved",
  "diagnostic_code": null
}
```

Illustrative `knowledge-reference` (`1.0`) payload for an unresolved initial retrieval failure (`branch_missing`):

```json
{
  "contract_type": "knowledge-reference",
  "contract_version": "1.0",
  "repository": "ZS912719/agent-knowledge-management",
  "knowledge_branch": "<configured-knowledge-branch>",
  "knowledge_commit": null,
  "context_index_path": null,
  "retrieval_mode": "github_api_process_free",
  "documents": null,
  "linked_task": {
    "issue_number": 11,
    "pr_number": null,
    "source_commit": "256705817dd790796813c90255dfcab117953549"
  },
  "availability_status": "branch_missing",
  "diagnostic_code": "github_branch_not_found"
}
```

---

## 6. Startup, installation, enablement, and permission boundaries

| Installation / enablement mode | Packages enabled | Provisioned side effects at startup | Minimum credentials / permissions |
| --- | --- | --- | --- |
| **Collaboration-only** | `shared-contracts` + `github-collaboration` | Zero SQLite databases, zero `.local/` mailbox/scheduler initialization, zero Git subprocesses, never auto-installs or auto-starts `local-execution` | `GH_TOKEN` / `GITHUB_TOKEN` with Contents read + Issues read (PRs read when reviewing); add Issues write only when `--allow-writes` is explicitly enabled |
| **Local-only** | `shared-contracts` + `local-execution` | Local SQLite/mailbox state only inside configured private `.local/` path; operates independently of GitHub connectivity | OS account workspace permissions + explicit local `execution-request` grant + provider credentials (if configured) |
| **Full + Sync** | All four subpackages (`shared-contracts`, `local-execution`, `github-collaboration`, `sync-coordinator`) | `sync-coordinator` runs as an explicit decoupled caller bridging local receipts to collaboration APIs | Combination of the two modes above; credentials remain environment/host-local and are never written to receipts or Git |

Permission invariants:
- Receipts, MCP outputs, and GitHub comments must never embed raw tokens, environment dumps, or machine-specific local filesystem paths.
- Own-author summary rules remain enforced: `github-collaboration` updates only its authenticated author's progress marker and refuses ambiguous multi-comment state for human reconciliation.

---

## 7. Open decisions carried forward to Issues #10–#14

This contract intentionally leaves the following operational choices open so downstream Issues confirm them explicitly rather than inheriting silent defaults:

| Downstream Issue | Unresolved decisions reserved for explicit confirmation |
| --- | --- |
| **#10 (`local-execution`)** | **Resolved in #10**: `ak` / `ak-coordinate` / `ak-schedule` emit `DeprecationWarning` from `0.2.0` with scheduled removal in `1.0.0` (pointing to `ak-local`); all 5 clients (`codex`, `claude`, `deepseek`, `antigravity`, `opencode`) retained for `read_only` / `scoped_write` via `execution-request` (`1.0`); `ak-local legacy inspect` (strict `?mode=ro`) and `ak-local legacy migrate` (verbatim copy + manifest); CLI `ak-local reconcile` + extended `settings.py` Tk GUI Human Reconciliation tab |
| **#11 (`github-collaboration`)** | **Resolved in #11**: PyPI `agent-knowledge-github` (`agent_knowledge_github`, entry `ak-github`, npm `bin/ak-github.cjs`); Python stdlib HTTPS (`urllib`) only; minimum fine-grained permissions (`Contents: Read`, `Issues: Read`, `Pull requests: Read`, plus `Issues: Write` only with `--allow-writes`); 7 read-only / 8 writable tools on `ak-github` while legacy `ak github` (`TaskTools`) retains 4/5-tool compatibility with `0.2.0 -> 1.0.0` `DeprecationWarning`; stateless by default (zero `.local/` or cache writes unless `--receipts-dir` is explicitly passed); local Git helpers relocated to `agent_knowledge/_git_local.py` |
| **#12 (`sync-coordinator`)** | **Resolved in #12**: PyPI `agent-knowledge-sync` (`agent_knowledge_sync`, entry `ak-sync`, npm `bin/ak-sync.cjs`); atomic JSON queue (`temp + fsync + os.replace` under `--sync-dir`); bounded backoff `[30, 60, 120, 300, 600]`s (`max_attempts=10`); `progress_intent` coalescing supersedes `pending_sync`/`unavailable_offline` intents without touching `reconciling` or `execution_receipt`; confirmed-absent writes park as `ambiguous_remote` (`requires_human_action: true`) by default unless `--allow-repost-confirmed-absent` / human `authorize_repost`; HTTP 401/403 escalates to `auth_or_permission_denied` and stops retries; `uncertain_execution` remains blocked from auto-sync |
| **#13 (Dedicated knowledge branch)** | **Resolved in #13**: Convention `team-knowledge-vault` (explicitly configurable, never auto-created or force-pushed); layout `Context-Index.md` + `topics/*.md` + optional `evidence/*.json`; process-free GitHub REST retrieval pinned to 40-char `knowledge_commit`; explicit `branch_missing` / `access_denied` / `unavailable_offline` / `stale_reference` responses; `knowledge-proposal` (`1.0`) requires `requires_human_approval: true` and compare-and-swap on `base_knowledge_commit` (`conflict_stale_revision`); legacy local knowledge stays local-only |
| **#14 (Acceptance & verification)** | **Resolved in #14**: Acceptance matrix documented in [two-plugin acceptance](two-plugin-acceptance.md) covering isolated `--prefix` installs, AST/runtime process guards, stub-agent scoped writes, injected outage reconciliation, `uncertain_execution` human parking, simulated two-device retrieval, and separate unrun-live/multi-account/provider reporting |

---

## 8. Validation

### What this proves
- The capability/responsibility matrix, dependency diagram, and `1.0` contract schemas establish a declared single owner for every operation and encode all five confirmed architecture boundaries plus decisions A1–A5 without conflicting authorities or hidden process-control backdoors.

### What this does NOT prove
- Documentation and contract definitions do not prove runtime process isolation, independent package installation, outage durability, reconnect reconciliation, provider execution behavior, or real two-device acceptance. Those claims require implementation and the explicitly scoped verification suites in Issues #10–#14.
