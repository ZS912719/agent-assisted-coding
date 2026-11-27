# Local role mailboxes and scheduler

The SQLite scheduler extends `Coordinator`'s candidate verification, feedback, bounded revisions
and baseline rules. New `ak-coordinate start` runs also use this implementation. Legacy `run.json`
runs remain recoverable by the legacy command; they are not imported or duplicated. Never run
two deployments against the same source task. No HTTP, brokers, UI automation or startup service
is installed. Python 3.12+, Git, and compatible standalone provider CLIs are required.

## State and authority

`mailbox_run` is a schema-1 aggregate in the existing SQLite `records` table. It contains a private
OS-owned task reference, coordinator state, immutable instructions, messages and attempts. The
existing database schema remains version 1: there is no DDL migration or rewrite of existing data;
unknown database or aggregate versions fail closed. This deliberately small serial queue stores
full snapshots; it is intended for bounded local runs, not a large general messaging system.

Each message includes `message_id`, `business_key`, run/correlation/causation IDs, recipient role,
type, task/proposal/feedback IDs, candidate commit and `candidate_digest` (approval digest), round,
status, attempts, availability, owner, lease expiry, increasing fencing token, timestamps, result
reference and structured error. The author output ID is reserved in the coordinator prompt; a
revision message's proposal/candidate/feedback references describe the **previous** candidate to
revise. The next author's output uses a new round-specific ID. Review messages reserve a feedback
ID and bind the exact new candidate. Old instructions are never retargeted to another candidate.

Statuses are `pending`, `claimed`, `running`, `succeeded`, `retry_wait`, `uncertain`, `manual`,
and `cancelled`. Message success means a verified service artifact; it does not mean acceptance,
formal approval or publication. Run outcomes separately include `awaiting_operator_review`,
`blocked`, `round_limit`, `no_progress`, `timeout`, `budget_exhausted`, and `baseline_changed`.
An acceptance recommendation leaves review/publication pending and creates no grant.

`deepseek` and `antigravity` are routing labels under the same OS account. They confer no independent
authentication, task ownership or security isolation. Space ACLs, private task ownership, proposal
access, candidate/digest currency and feedback association apply before dispatch and retrieval.
Operator review/grant/publish remain excluded from MCP.

## Configure and deploy

Use the client configuration documented in [revision-loop.md](revision-loop.md). Create a new local
configuration from [the example](../examples/mailbox-config.json), replacing all placeholders;
provision the private space in that state file first. Use a fresh state/session destination.
The configuration includes `state`, `space_id`, `source`, `task`, `author`, and `reviewer`; configure both
standalone CLIs' stdio MCP explicitly against the same new SQLite file. Desktop settings are not
copied or assumed to apply. The scheduler never changes login, models, permissions or MCP settings.
Select the Harness profile with `author.profile`; choose models and documented overlays through
each client's `args`. `command` and `args` are argv arrays; no shell is used. On Windows use the
documented executable/Node entry point, rather than `.cmd` or shell strings.
Adapters must run the foreground headless client until work finishes. Detached/background client
modes and independently surviving helper trees are unsupported; inspect the whole original tree
before using manual exited-tree confirmation. Root process identity cannot certify detached work.

Optional scheduling values: `poll_interval=2`, `lease_seconds=30` (3–3600), `max_attempts=3` (1–10),
`max_rounds=3`, `author_timeout=300`, `reviewer_timeout=300`, `total_timeout=1200`. One round means
one author execution followed by one review; the initial task is round 1. The total deadline
includes downtime. `max_tokens`, when set, counts observed usage and cannot enforce a monetary cap.
Each client's optional `environment` maps **target variable names to existing source variable
names**, e.g. `{"PROVIDER_API_KEY":"LOCAL_PROVIDER_API_KEY"}`. Values are read only for process launch
and are never persisted as configuration values. Environment is otherwise inherited. Missing
variables block execution; no credential dump is recorded. Never put secrets in tasks or argv.

```powershell
python -m agent_knowledge.scheduler preflight --config .local/mailbox-config.json
python -m agent_knowledge.scheduler create --config .local/mailbox-config.json --run-dir .local/mailbox-run
python -m agent_knowledge.scheduler step --run-dir .local/mailbox-run --dry-run
python -m agent_knowledge.scheduler step --run-dir .local/mailbox-run
python -m agent_knowledge.scheduler run --run-dir .local/mailbox-run
python -m agent_knowledge.scheduler status --run-dir .local/mailbox-run
python -m agent_knowledge.scheduler stop --run-dir .local/mailbox-run
python -m agent_knowledge.scheduler resume --run-dir .local/mailbox-run
python -m agent_knowledge.scheduler cancel --run-dir .local/mailbox-run
```

Installation also provides `ak-schedule`. `create` never calls a model and refuses an existing
directory. `step` executes at most one instruction, including reconciliation-only recovery.
`--dry-run` reads state without claiming, changing records, preflighting, or calling models.
`run` and `resume` stay resident while idle, with ordinary program polling and no model calls.
Timeout, uncertain and preflight-blocked outcomes park the current invocation; they do not
automatically advance on a late response. `resume` signals an existing resident scheduler through
the run record, or starts one when no instance is active. Stop/cancel also work while parked.
Terminal advisory outcomes remain inspectable until stop, cancel or a signal ends the scheduler.
An optional deployment can launch this command in a user-managed terminal or process supervisor;
no Windows login item or background service is automatically created.

`scheduler.json` contains only the SQLite/run locator. SQLite is authoritative; it is not mirrored
into a second `run.json`. Prompt, redacted stdout/stderr, exit code, parsed events, session IDs and
usage are local attempt files. The run aggregate retains dispatch/launch/exit/recovery state and
each record mutation appends an event atomically. Protect these files using OS permissions.

## MCP discovery and messages

The three new MCP tools are `send_message`, `list_mailbox(run_id, recipient_role)`, and
`get_message(run_id, message_id)`. `send_message` accepts the run's reserved instruction only;
it cannot create arbitrary tasks or replace a pinned candidate. To retry an older instruction,
pass its `business_key` and original fields: identical inputs return the original receipt,
conflicting content is rejected. `list_mailbox` returns active work for the requested known role.
Use `status` to see complete history, including terminal receipts and reserved instructions.
Claims, renewals and completion are Python scheduler APIs, absent from MCP/operator dispatch;
agents only create proposals and advisory feedback through the existing tools.

## Consistency, interruptions and manual intervention

A separate nonblocking OS lock allows one effective scheduler per resolved SQLite location. It
also guards legacy coordinator execution against overlapping a new scheduler deployment. It
is held throughout the scheduling loop but never holds the service mutation lock while a child
runs. Claims/renewals use short service locks, aggregate CAS, owner, expiry and fencing checks.
Expired workers cannot complete or hand off. Expired execution leases are **not** automatically
reclaimed: a provider might already have performed the request.

Service artifacts precede handoff. The recovery key is the persisted round's reserved proposal
and feedback IDs. Receipt, workflow advance, next instruction and event commit in one aggregate
transaction. A crash before this commit leaves the original message recoverable; a crash after
it leaves the next message already present. Reconciliation validates baseline, nonempty pending
proposal, source snapshot, evidence, policy and exact effective feedback before advancing.

Child pipes are consumed with `communicate`; timeout/stop terminates the child process tree.
The launch callback records PID **and kernel creation time**. Recovery refuses to advance while
the matching process lives, or when identity cannot be checked. PID reuse is not process identity.
A crash between process creation and identity persistence is ambiguous. After verifying that
the original child tree has exited, an operator may use `step --confirm-exited` to permit artifact
reconciliation. This flag does not authorize another model call. Without a valid artifact the
message stays uncertain, including exit code 0 with a missing proposal/feedback. No automatic
paid replay occurs; inspect logs/provider session and resolve manually or deliberately create a
new run. New-process launch is supported; provider session resumption is not silently substituted.

OS process-creation failures before any client code executes enter `retry_wait`, with a delay of
`lease_seconds`, and reach `manual` at `max_attempts`. The internal lease API also supports bounded
known-safe scheduling retries. Unknown model outcomes never enter that retry path.
Missing/incompatible CLI leaves `blocked_preflight`. CLI preflight checks help/version only; it
does not certify login, model entitlement, permissions or CLI MCP loading. Budget, blocked advice,
unchanged candidate trees after requested changes, round limit and changed publication baseline
all stop new calls. Cancellation is irreversible and cannot retract earlier service/provider writes.

The parent cooperatively checks stop and renews leases while consuming pipes. Abrupt parent death
can leave a live child: restart inspects its identity before progressing, never launches the same
message again, and records uncertainty when verification is impossible. No exactly-once model-call
guarantee or adversarial same-account sandbox is claimed.
