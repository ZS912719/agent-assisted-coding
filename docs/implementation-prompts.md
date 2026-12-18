# Implementation prompts

## Preserve structured availability results during knowledge blob download failures (Issue #21) — 2026-12-10

> Fix Issue #21 in `fetch_knowledge_reference()` (`packages/github-collaboration/agent_knowledge_github/knowledge.py`) on a branch from `main` without altering `read_knowledge_document()`, `fetch_repository_context()`, `verify_proposal_against_remote()`, or `packages/shared-contracts/`. Apply a shared error-translation helper consistently across branch commit, tree, index blob, and subsequent document blob fetches: map `rate_limited` to `availability_status="unavailable_offline"` with `diagnostic_code="github_rate_limited"`, `unavailable_offline` to `"github_unavailable_offline"`, and `auth_or_permission_denied` to `availability_status="access_denied"` with `"github_access_denied"`. Discard any partial retrieval and preserve raised exceptions for malformed blob content and untranslated post-branch `GitHubError`s. Add focused fault-injection tests at both index and subsequent document blob stages, verify Python and npm suites, update docs/prompt/local progress/local vault, push the branch, and open a linked PR without merging.

Approach: extracted `_translate_retrieval_error()` in `packages/github-collaboration/agent_knowledge_github/knowledge.py` and wrapped both `_fetch_blob()` call sites inside `fetch_knowledge_reference()`. Added four fault-injection test methods in `tests/test_knowledge_branch.py` covering `rate_limited` vs `unavailable_offline` diagnostics, index-blob failures, subsequent-document failures discarding partial fetches, and exception preservation for `not_found`/`http_error`/malformed content.

Result: implemented in `0804cbe` on `fix/issue-21-blob-availability`. `tests/test_knowledge_branch.py` passed 8/8 (21 subtests); full Python suite passed 75/75 (23 subtests); `npm test` passed 5/5; `npm run test:package` passed 1/1. Fault-injection tests prove contract-shaped responses for the enumerated mid-retrieval failures and do not prove live GitHub throttling, cross-account permissions, or global network reliability.

## Prepare host-managed two-device MCP discovery — 2026-11-30

> Use this workstation as the authoritative state and knowledge Git host for a two-device test.
> The initial acceptance criterion is that Harness on the second device can configure its MCP
> client plugin, connect to this host and discover its tools. Fetch remote branch updates first,
> compare the active checkout with the newer development branch and fast-forward compatible
> changes before implementation. Inspect shared dispatch, identity, ACLs, store, stdio protocol,
> packaging, tests and the relevant local knowledge vault with git show. Add the smallest complete
> read-only Streamable HTTP endpoint using the standard library: TLS off loopback, a random bearer
> token mapped to a fixed non-operator principal and one allowed space, strict Host/Origin and
> bounded JSON-RPC validation, protocol negotiation and JSON POST responses. Expose server_info
> plus existing accepted-knowledge search/impact with existing ACLs; never expose writes, review,
> grants, publication, automatic remote workers or host filesystem operations. Provide preparation
> of fresh isolated state, private secret storage, a short-lived IP-bound certificate, host/firewall
> launch scripts and a portable Harness configuration/certificate/no-model probe bundle. Do not
> overwrite existing sessions, client profiles, model settings or project databases. Exercise real
> HTTP/TLS, malformed/unauthenticated requests, identity/space/document ACLs, pending isolation,
> concurrency, operator denial, original stdio compatibility and packed installation. Start the
> prepared listener on the actual LAN IP and check it with Node and the installed Harness SDK
> without model calls; report host-only evidence separately from second-device acceptance.
> Document administrator/network limitations, update README overview/architecture/technical
> choices and repository description, English prompts/results, ignored Chinese LOCAL_PROGRESS.md
> and local vault/context index. Commit locally with focused English Conventional Commits.

Result: fetched origin and fast-forwarded the clean local main from f516715 to the existing
0ac8991 development head, then created codex/two-device-mcp. Implemented three read-only tools
over authenticated HTTPS and a fresh isolated host/client preparation flow. The host-side Node
probe and actual installed Harness MCP SDK negotiated 2025-06-18 and discovered all three tools
with verified TLS and no model calls. Focused regression: 26 passed, two PostgreSQL skips;
npm launcher: five passed; offline package installation: one passed. Windows denied creation
of the scoped firewall rule because the current process lacks administrator rights. A ready
administrator script and a private client handoff are provided. Second-device Harness discovery
is pending. No existing database/profile, provider settings, scheduler, startup service, knowledge
publication or remote source branch was changed by the new endpoint. GitHub About was updated
to describe the host-managed/read-only remote scope and verified in the repository UI.

## Clarify the project overview and GitHub description — 2026-11-30

> Add an opening overview paragraph to the README explaining the problem the project addresses
> and its implemented features. Inspect current documentation and implementation, then describe
> project context retention, versioned Markdown, evidence-linked proposals, accepted knowledge
> retrieval, CLI/MCP access and local agent collaboration. Preserve the single-workstation and
> operator-controlled review/publication boundaries. Update the existing GitHub repository
> description with a concise matching summary. Keep README paths relative, record the outcome,
> update ignored Chinese progress and relevant local knowledge, and use an English Conventional
> Commit for the documentation changes.

Result: Added the README overview and saved the matching GitHub About description, verified
on the repository page. This is a documentation and repository metadata update; runtime behavior
is unchanged. Validation covers the diff, README path policy and ignored progress tracking.

## Add OpenCode MCP configuration and mailboxes — 2026-11-30

> Adapt the team-knowledge MCP plugin for OpenCode and provide its mailbox interface without
> affecting existing functionality. Trace the adapter registry, CLI/preflight, process lifecycle,
> structured output, routing/schema generation, team inbox/approval and npm packaging; read the
> relevant local vault using git show. Check official OpenCode documentation and installed help.
> Reuse the shared stdio server, queues and managed-team workflow. Add an explicit side-effect-free
> OpenCode configuration generator usable from Python and the packed npm launcher, binding local
> state and a stable logical worker ID, and distinguish V1/V2 MCP formats. Support OpenCode 2 as
> either scheduler participant with a fresh standalone foreground server, literal argv/JSONL,
> no automatic approval and no resume/server/workspace/command overrides. Retain session IDs and
> observed usage. Keep all four existing adapters and their defaults, schema-v1 history, ACLs,
> idempotency, fencing, duplicate checks, work approval, uncertain recovery and publication limits.
> Add focused literal-argv/configuration/real-stdio/inbox and both-phase scheduler regressions,
> validate the independently installed npm archive, and run the existing suite. Test actual
> OpenCode connection in an isolated no-model workspace if possible. Preserve host settings,
> credentials, real databases and existing sessions; do not call providers, publish or push.
> Update English usage/prompt/results, ignored Chinese LOCAL_PROGRESS.md and the local vault/index;
> commit focused changes with English Conventional Commits.

Approach: extend the existing client registry and shared output parser; expose `ak opencode-config`
as a read-only JSON-fragment builder and package the OpenCode guide/managed example. The existing
`team_inbox` is the logical-worker mailbox; legacy run mailboxes route by the new `opencode` kind.
Validation results are recorded in [validation](validation.md).

Result: installed OpenCode v2.3.2 connected to the generated MCP entry in a temporary private
server; the isolated fixture's run/inbox were provisioned and left stopped with unattended consent
revoked. Full sandbox regression: 161 passed, two local-Git tests failed on MSYS sandbox access
and both passed isolated unrestricted retries, three environment-dependent skips. OpenCode
configuration/inbox: 11 passed; npm launcher: five passed; offline archive: one passed. No models,
existing client configuration changes, real-database edits, publication or remote push.

## Expose optional unattended scheduling in a local configuration GUI — 2026-11-29

> Correct the earlier blanket exclusion of unattended scheduling: make it a default-off option
> for managed local collaboration, exposed in a plugin configuration GUI. Inspect the current
> task/role approval, scheduler/legacy coordinator, worker environment, process cancellation,
> package and tests; read local vault notes with git show. Verify what existing host MCP settings
> UIs actually provide using official product documentation, and distinguish connection settings
> from this plugin's business configuration. Use a dependency-free Python/Tk local operator
> window with project selection, persistent toggle, reason, Save and Reload; provide a CLI
> fallback when Tk/display is unavailable. Do not assume an arbitrary checkbox can be injected
> into every host. Store consent with a revision; reject stale policy edits without treating
> ordinary progress/heartbeat updates as conflicting policy changes. Let a human's concrete
> scheduler create command approve only its exact bounded config, source baseline, participants,
> feature/scope and budgets. Require distinct confirmed local author/reviewer IDs and capabilities,
> reuse duplicate registration and preserve unresolved work. Gate workers by phase, config digest,
> role, deadline and consent revision; inherit the exact worker agent ID. Revocation must stop new
> dispatch and deny further MCP writes while normal process polling requests child-tree shutdown.
> Off then On must not revive old approvals. Preserve uncertain-call/no-automatic-replay, human
> external-instruction approval, advisory/publication boundaries, operator-only setting changes,
> readable progress records and idempotent completion broadcasts. Retain legacy reads and status/
> stop/cancel, keep old file-state coordinators excluded, and do not start models on GUI Save.
> Add functional Tk widget/controller, actual stdio worker-permission, bounded cycle, role/scope,
> duplicate, phase, cancellation/revocation and offline-package checks. Update English deployment
> docs and prompt/results, ignored Chinese LOCAL_PROGRESS.md and the local-only knowledge vault;
> make focused Conventional Commits. Preserve installed clients, real databases, credentials and
> source projects; do not call models, install startup services or deploy networking/cloud services.

Result: the GUI is opened through `ak configure`; the same policy is readable through MCP
`team_status` and writable only through the local operator transport. See
[unattended settings](unattended-settings.md) for launch, concrete task approval and revocation.
Final checks are recorded in [validation](validation.md).

Implementation commit: `54b4b77`. Full Python regression passed 131 with two PostgreSQL skips
(599.42 seconds); subsequent final unattended tests passed 8/8 (69.29 seconds), including actual
Tk widgets and real stdio worker revocation. The offline npm archive check passed 1/1. The earlier
combined managed-team follow-up passed 28/28; overlapping test counts are not added together.
Provider-model calls and changes to installed clients: zero.

## Implement human-approved onboarding and duplicate-aware team development — 2026-11-29

> Implement the first stage of out-of-box collaboration, following the discussed design: require
> a user-confirmed functional role and task boundary, display external mailbox instructions and
> require exact human permission before execution, retain a human-readable Markdown team record
> with target-project progress, and reduce duplicate development through preflight knowledge/inbox
> inspection, atomic work registration, and completion broadcasts. Trace existing service, ACL,
> MCP/client schemas, task/proposal/feedback, scheduler/coordinator, storage, host and package callers.
> Inspect relevant local vault notes with git show. Reuse schema-v1 records/events and the local
> mutation lock. Introduce stable logical agent IDs without claiming new authentication. Keep setup,
> role confirmation, exact-digest decisions and recovery operator-only; never expose self-approval
> through MCP. Return complete preflight context and reject stale team/knowledge/evidence snapshots,
> enforce structured capability/path boundaries, prevent duplicate concurrent starts, preserve
> expired work until human reconciliation, and record intentional overlap justifications. Save
> reported completion and recipient informational messages in one aggregate transaction, with
> idempotent retries and offline inbox recovery. Keep reported results distinct from accepted
> knowledge and publication authority. Generate Markdown atomically beside local SQLite, exclude
> restricted knowledge, preserve the previous valid file on failure, expose synchronization status
> and retry through team_status. Fail closed for legacy MCP mutations without onboarding; retain
> legacy reads and unmanaged Python/operator workflows. Prevent old unattended schedulers and the
> built-in host from bypassing managed authorization. Do not alter historical test sessions,
> original target projects, model settings, credentials or installed client configuration. Do not
> add network services, cloud deployment, notification claims or provider-model calls. Add focused
> authorization, concurrency, recovery, privacy and actual stdio/CLI regression tests; run relevant
> full checks and offline packaging tests. Document migration and deployment, update ignored Chinese
> LOCAL_PROGRESS.md, update the local-only knowledge vault/context index, and split delivery into
> focused English Conventional Commits. Do not push the knowledge vault or modify long-term memory.

Result: implementation and verification are recorded with the delivery commits and in
[team onboarding](team-onboarding.md). Exact test outcomes are maintained in
[validation](validation.md).

Delivery stage 1: `924660c` adds the team/service core, operator confirmation, preflight checks,
work leases, completion broadcasts and recoverable Markdown records. Stage 2 exposes 28 MCP
tools, accessible-project discovery, persistent-role restoration and exact CLI review, gates
legacy mutations and prevents scheduler/host bypasses. Stage 3 documents installation/migration
and includes the new guide in the offline npm package. No live client or historical state is changed.

Validation: full Python regression 121 passed/two PostgreSQL skips (518.61 seconds); final
post-refinement contracts 7 passed (22.46 seconds); npm launcher 5 passed and offline package 1
passed. Stage 2 commit: `59fe016`. No provider-model calls or remote deployments were performed.

## Make mailbox run discovery host-compatible — 2026-11-29

> Recheck the clean worktree and the current mailbox/MCP schemas. Change only the agent-facing
> `list_mailbox_runs` input schema so `recipient_role` is an optional non-null string enum of
> deepseek, antigravity, codex and claude; callers omit it to list all roles. Keep the service
> signature, space ACL, private-run filtering, reserved instructions and message behavior
> unchanged. Add a focused regression asserting the agent transport still lists 19 tools, the
> role enum contains no null, and `recipient_role` remains optional only on `list_mailbox_runs`.
> Run the focused schema test, the mailbox/scheduler suite and a real stdio schema check. Document
> the omission semantics, record the change in `LOCAL_PROGRESS.md` and the local vault, and commit
> locally; do not start models, mutate live mailbox state, push, or publish.

Result: `list_mailbox_runs.recipient_role` now exposes a non-null four-role enum and remains
optional; no service, ACL, workflow or message behavior changed. The focused schema test passed
2/2 and the scheduler/mailbox suite passed 26/26 in 449.12 seconds. A new stdio process listed 19
tools, returned the non-null schema, and accepted both the omitted role and `deepseek` role
against a read-only state copy. The already-running DSH MCP connection keeps its previous schema
until the client reloads or restarts the server.

## Configure Codex global knowledge MCP — 2026-11-28

> Configure only Codex's user-level knowledge MCP, excluding Antigravity, DeepSeek and Claude.
> Inspect the supported CLI and existing settings without exposing credentials. Provision a new
> independent local database and empty private space instead of reusing historical test sessions.
> Back up the user configuration, add team-knowledge with explicit Node/Python/launcher paths and
> consistent --state/AK_DATABASE_URL binding, and preserve every existing model, auth and MCP
> setting. Verify CLI registration, actual stdio discovery and read-only mailbox/search calls;
> do not start models, change approval policy, import/publish knowledge or push the vault.

Result: global `team-knowledge` is registered in the user's Codex config. Its local data lives
under ignored `.local/global-knowledge/`, with empty space `local-team` and a separate knowledge
Git repository. CLI readback, 19-tool stdio discovery, `list_mailbox_runs` and `search` succeeded.
The Codex CLI unexpectedly dropped existing `node_repl.args` while saving; the original settings
were restored byte-for-byte as a prefix, followed by only the new entry, and semantic equality
was rechecked. Existing model/auth/other MCP settings and other clients are unchanged. Protected
local backups, installation report and transcript remain ignored. Model calls/publications: zero.
Reload MCP or restart Codex to expose the new server in subsequent sessions. No application code
changed; verification used the actual registered command rather than a simulated client.

## Recheck DeepSeek after local credential setup — 2026-11-27

> Exclude Claude Code. Retry the existing DeepSeek headless profile and provider route once in a
> new isolated directory, using structured output, a fixed no-tool response marker and a 60-second
> timeout. Do not print credentials, alter client settings or replay an uncertain call. Record
> actual model connectivity separately from MCP/mailbox verification and update local validation.

## Check real CLIs and add Codex/Claude mailboxes — 2026-11-27

> Recheck current worktree, repository rules, local vault with git show, installed agy/dsh/codex
> entry points and current official headless references. Use fresh ignored sessions to check real
> help/version and at most one bounded no-tool marker request per compatible client. Distinguish
> CLI compatibility, model response, MCP access and full mailbox execution. Do not change user
> credentials, models, Desktop/IDE settings or existing sessions. Preserve a missing Claude CLI
> and DeepSeek credential errors as explicit blockers instead of installing or switching providers.
> Centralize the four provider invocation contracts, allow Codex and Claude as either author or
> reviewer, derive mailbox routing from the configured kind, and reuse existing schema-v1 records,
> leases, feedback, candidate checks, idempotency and publication boundaries. Add MCP discovery
> of only the caller's accessible private runs so clients can find their run IDs. Reject implicit
> session attachment, background/remote modes, shell launchers and permission-bypass switches.
> Keep Codex read-only and deny unapproved Claude tools. Preserve thread/session identifiers and
> normalize observed input/output token usage when no total is reported. Add simulated client
> cycles, real stdio calls, permission/privacy/legacy regression tests, sample configuration and
> a reusable bounded CLI probe. Explain that plugin installation alone does not implement remote
> worker registration, shared authenticated transport or cross-machine authorization; document
> those next-stage requirements without adding a network stack or weakening local ACLs. Update
> ignored Chinese progress and the local vault/context index, make focused local Conventional
> Commits, and never push the knowledge vault or change Codex long-term memory.

## Deliver the implementation on a new branch — 2026-11-27

> Check the clean worktree and existing local implementation commits, fetch the current remote
> refs, switch to codex/role-mailboxes-scheduler, and commit this delivery instruction. Push the
> new source branch to the repository's existing origin without force-pushing or changing remote
> main. Keep team-knowledge-vault local pending explicit authorization for that additional push.
> Verify the new remote source ref matches its local commit. Preserve
> ignored session/progress files and do not change Codex long-term memory.

## SQLite role mailboxes and one local scheduler — 2026-11-27

> Inspect clean/dirty Git state and preserve existing work. Read team-knowledge-vault architecture,
> feedback/revision and context-index notes with git show, then trace service/store/locking,
> client/MCP/CLI, coordinator, tests and local-team docs. Extend the existing structured feedback
> and Coordinator rules rather than creating another feedback protocol. Persist two logical role
> queues (deepseek author and antigravity reviewer) in an explicit schema-1 SQLite run aggregate
> using existing records/events CAS. Preserve private OS task ownership, space/proposal ACLs,
> exact candidate/digest/feedback associations and historical immutable instructions. Include
> business idempotency, correlation/causation IDs, bounded attempts, independent message leases,
> availability, increasing fences and structured receipts/errors. Commit state/event changes and
> receipt/next-message handoff together; reconcile service artifacts after interruption using
> deterministic reserved IDs. Extend Coordinator via a SQLite-backed Scheduler, retain legacy
> run-file recovery and route new coordinator CLI starts to the scheduler. Provide create,
> preflight, resident run, single step, dry-run, status, stop, resume and cancel. Use a separate
> fail-fast scheduler lock, short service mutation locks, argv child launches, pipe consumption,
> heartbeat renewals, deadlines and process-tree termination. Record PID plus OS creation time;
> live/unknown processes block progress, ambiguous launch windows require explicit exited-tree
> confirmation, and missing artifacts never trigger automatic paid replay. Reuse exact feedback,
> request-changes/accept/blocked, unchanged-tree detection and round/budget limits. Keep review,
> grant and publish operator-only. Inspect actual installed CLI help and official documentation;
> never change Desktop/IDE settings, use UI injection, overwrite historical sessions or modify the
> original opt-population repository. Test simulated providers and actual stdio/process plumbing
> separately, then perform no-model preflight in a fresh local session. Only if compatible CLI,
> login, model and MCP permissions exist, run at most two real read-only audit rounds with pending
> proposals. Otherwise record blockers and zero real calls. Update usage/design/workflow/testing
> docs, ignored Chinese LOCAL_PROGRESS.md and the vault/context index; make focused English
> Conventional Commits, retain a development branch, and never push, publish packages, install
> startup services, add networking/authentication or update Codex long-term memory.

Implementation stages: first add the mailbox service/transport contract; then add the scheduler,
shared subprocess extension and regression coverage; finally record deployment and verification
evidence and update the knowledge branch without overwriting its existing history.
Legacy and new executions share the database-level scheduler lock; validate that legacy recovery
cannot overlap the new resident deployment. Check real historical schema compatibility only on
a read-only backup copied into a fresh ignored session.

## Structured feedback and bounded local revision runs — 2026-11-27

> Inspect current Git state, callers, service/storage/client/MCP/CLI/locking code, tests, local-team scripts and design/workflow documentation. Read relevant team-knowledge-vault notes with git show and inspect the four historical opt-population-team reports without editing them or the original source project. Implement immutable, idempotent structured advisory feedback bound to proposal ID, exact candidate commit and approval digest, with server identity/time, stable actionable issues, evidence references, limitations and explicit correction links. Preserve existing proposal/space access and operator boundaries. Reuse schema-v1 records/events without a destructive migration. Expose accurate MCP schemas and proposal-scoped discovery including effective and superseded records. Implement a durable local CLI coordinator for DeepSeek Harness headless and Antigravity CLI, using explicit argv/profile/model/workspace configuration and actual help/version preflight. Default to three author-review rounds; enforce step/total timeouts, stable attempt/artifact IDs, stop/status/resume, source/knowledge baseline checks, no-progress detection, artifact verification, usage capture and conservative uncertain-call reconciliation without automatic paid replay. Never approve, grant, invalidate or publish. Test simulated client outcomes separately from real stdio transports and provider-model calls. After simulation and no-model preflight, allow at most two real read-only audit rounds in a new isolated session only if supported CLIs, authentication and permissions exist. Preserve all original client model settings and historical artifacts. Update English docs, this reproducible prompt, ignored Chinese LOCAL_PROGRESS.md and the knowledge vault/context index; make focused local Conventional Commits, restore a development branch, and do not push, publish packages, deploy services or update Codex long-term memory.

## Connect opt-population-reconstruct for local team testing

> Scan opt-population-reconstruct without changing its source, identify its actual Git revision and evidence, configure a shared local MCP knowledge workspace, add source-backed team knowledge, and provide complete prompts for two other agents explaining their tasks and required outputs. The user specified same-computer clients: Antigravity IDE and DeepSeek Harness. Reuse stdio with one SQLite state file and a separate knowledge Git repository; preserve the same-OS-identity limitation instead of introducing remote service mode or forged client identities. Capture a pinned source snapshot, distinguish historical results from current short checks, seed four locally reviewed knowledge documents under the user's authorization to add team knowledge, prepare distinct tasks and offers, and save machine-specific configuration and prompts only in ignored local state. Merge only the new MCP entry into each client's existing configuration with backups and preserve their models and other tools. Fix MCP evidence schema types so real clients can submit structured references and limitations. Verify source pinning, draft/accepted boundaries, real three-process shared reads and writes, source tests and independent final-CSV validation; report skips and untested client/model behavior accurately. Agents must audit separate concerns, use MCP for evidence and pending proposals, preserve original inputs/results, and return real task/commit/hash/log/proposal identifiers. Record progress in Chinese, update the project vault and commit focused changes; do not invoke models, push remotely, or publish a network service.

Implementation split: first correct evidence schemas with an independent regression check; then add the pinned fixture, provisioning and client installation scripts, read-only role prompts, real-process connectivity check and documentation. Include linked setup/validation documents in npm archives while excluding all machine-specific session state and configuration backups.

## Add an npm installation entry point

> Add npm packaging and installation/startup scripts for the existing Python CLI and stdio MCP server, and explain the advantages and limits of npm compared with Python installation. Preserve Python 3.12+ as the backend runtime and the original Python entry point. Bundle the dependency-free SQLite application source in a private npm archive, provide an ak executable, detect a compatible Python runtime with an explicit AK_PYTHON override, and offer an explicit Python/Git check without automatic downloads or pip installs. Preserve caller-relative data paths, literal arguments, stdio protocol output, process exit status, OS identity, and operator/agent boundaries. Include focused launcher and real subprocess tests, verify the packed archive can be installed and run outside the checkout, exclude local state and secrets from the package, document reproducible team installation and MCP launch commands, update the project vault and ignored Chinese progress record, and commit the change using Conventional Commits. Do not publish to the npm registry or deploy a remote service.

## Apply Ponytail to this repository

> Apply the workspace instructions from DietrichGebert/ponytail to this repository. Use the upstream compact rules as a basis for a root `AGENTS.md` that applies automatically to agents that read it. Keep the integration at repository scope and preserve project conventions for code, commits, the README, progress tracking, and the knowledge vault. Record this prompt with the change, verify that the progress file is ignored, and commit the repository instructions using Conventional Commits.
# GitHub-first delivery — 2026-11-30

Request: Implement the agreed GitHub-first collaboration design in this chat. Assign issues
#1–#4 to ZS912719 and implement them sequentially. Keep the MCP lightweight; build shared CLI
logic and executable agent instructions; use OpenCode for evidence-based feature overlap checks.

Approach: Preserve existing host modes. Separate task authority (Issues), delivery (PRs),
durable context (Markdown), and private receipts. Use explicit executor assignment rather than
distributed claims. Add context/templates, adapter, reviewer, then Actions in focused commits.

Preflight: Remote refs checked and fetched. origin/main is an ancestor of the current branch;
no upstream commits need merging. No existing Issues or open PRs were found. Created #1–#4
with scope/acceptance/validation fields and assigned them as requested.

Issue #1 result: Added the Team task YAML form, PR template, capability index, decision record,
human workflow, agent instructions, and README architecture. Further implementation follows.

Issue #2 result: Added repository-bound GitHub task reads, paginated related work, committed context snapshots, opt-in progress updates and ignored receipts. Shared TaskTools serves CLI and four/five-tool MCP without database provisioning. Existing MCP delegates to the same protocol loop. Authentication is per device; comment updates do not claim a distributed lease. Validation: focused adapter and existing MCP regression tests, with results recorded in the validation log.

Issue #3 result: Added task/PR overlap checking through the existing foreground OpenCode argv contract. Exported exact commits as text-only snapshots, isolated config and environment, denied tools except read/glob/grep, and bound validated findings to source lines and subject digest. Invalid/missing provider responses produce incomplete receipts and exit 2; no automatic replay or model approval. Added deterministic snapshot, evidence, environment and failure regression tests.

Issue #4 result: Added trusted CI preparation, bare source fetch, OpenCode execution and a separate
GitHub Actions bot publisher. The workflow supports manual task/PR checks, ready-labeled Issues,
and overlap-review-labeled PR updates. It pins official Actions by verified SHA and OpenCode
2.3.2, does not execute untrusted PR code, and rechecks commits and content before publishing.
Own bot summaries and noisy timestamps do not invalidate requirement bindings. Regression tests
cover source-fetch credentials, stale/retargeted/tampered reports, snapshots and workflow structure.
Packaging includes new tools and guides; the installed npm executable exposes GitHub tool discovery
without initializing a database. Validation outcomes and live gaps are in docs/validation.md.

Live read-only validation found that standalone entry points inherited Windows legacy stdout encoding. Follow-up fix: force UTF-8 for task/review CLI and the common stdio protocol loop, with a non-UTF-8 environment regression. Actual GitHub MCP read-only discovery retrieved all four assigned Issues and committed context and denied writes; model calls: zero.

Final verification: full Python run 213 passed/two PostgreSQL skips; final changed-path run
39 passed/two PostgreSQL skips; npm launcher five passed and offline package one passed.
Runs overlap and the full run started before final edits. See docs/validation.md for commands,
live read-only evidence and the unexecuted provider/hosted-CI/two-device acceptance boundary.
Repository About description was synchronized. Deliver only the feature branch; do not merge
the default branch, push the local knowledge-vault branch, or change user model/auth settings.

Delivery: pushed and verified codex/github-first; updated the existing local knowledge-vault
topic and context index without pushing that branch. Actual writable progress updates created
one in-review summary on each Issue #1–#4, and all four identical repeats were no-ops. Execution
allocation in Issue bodies now identifies the current chat; Issues remain open for review and
provider/hosted-CI/two-device acceptance is pending. No default-branch merge was performed.

## Configure hosted Actions and OpenCode onboarding — 2026-11-30

Request: Commit/push the changes, configure GitHub Actions now, and provide a paste-ready OpenCode connection prompt. The user selected DeepSeek V4.1 Flash. Reuse assigned Issues #2–#4. Remote refs were fetched and unchanged; existing Issues/PRs were checked. Repository Actions was enabled, with zero workflows, variables or secrets. The installed OpenCode catalog and DeepSeek documentation identify the requested model as deepseek/deepseek-flash.

Approach: Add Linux/Windows secret-free checks that run from the feature branch, validate overlap model/key configuration before executing it, gate publication on an existing artifact, configure only non-secret repository settings, and document a read-only OpenCode MCP onboarding prompt. Do not copy desktop credentials or merge the 9,000-line development delta into main without an explicit decision. Model-backed execution still requires the repository secret.

Activation refinement: main is approximately 9,000 lines behind the development branch. Support an operator-controlled OPENCODE_TOOLS_REF immutable runtime pin so a workflow-only activation PR can enable Actions without silently merging unrelated development. The publisher still uses the exact checkout commit. Repository variables select deepseek/deepseek-flash and DEEPSEEK_API_KEY, labels ready/overlap-review exist, and default workflow permissions are read with PR approval disabled. No provider secret was copied or created.

Local verification before hosted CI: 76 GitHub/CI/overlap/adapter tests passed (14.89 seconds); offline package test passed and includes the onboarding prompt. Tests exercise missing/available key configuration without disclosing values and accept empty successful GitHub API responses for repository setting writes. Hosted results will be recorded after the branch push.

Hosted delivery result: source commit abd1f92 passed the actual Linux and Windows Actions run
46501297611. Pinned that runtime through OPENCODE_TOOLS_REF. Created a one-file activation
PR #5, then merged it only after the user explicitly approved activation. Main now contains the
review workflow at 3d6561d without the other approximately 9,000 lines of development changes.
Actions reports the workflow active. The provider Secret is still needed for a model-backed run;
provided the direct repository secret form to the user. Onboarding prompt is available at
docs/prompts/opencode-github-onboarding.md. Further verification must not be inferred from
secret-free CI. Record any later provider-backed result separately.

First model-backed workflow 46502613566 passed setup, authenticated source preparation/fetch,
and OpenCode launch, but the response failed JSON parsing. Its incomplete report was correctly
published to Issue #4. No automatic replay occurred. The original raw response was not retained,
so the precise first-response cause cannot be established from its artifact alone. Inspection
found two reproducible parser defects: blank NDJSON lines were decoded as JSON and intermediate
assistant narration was concatenated with the final answer. Fix: ignore blank lines, group by
assistant message/step, parse only the latest answer, preserve all schema/evidence checks, and
add content-free format diagnostics. Focused regressions cover multi-part fenced JSON, step
boundaries, refusal to fall back to an older answer, and diagnostic privacy.

Parser-fix verification: 80 GitHub/CI/overlap/adapter tests passed in 15.60 seconds. Push the new runtime, wait for hosted checks, then perform one deliberate post-fix acceptance run; do not blindly rerun the previous revision or claim its discarded response was diagnosed.

Second acceptance run 46504118429 also produced an incomplete report. Its safe diagnostics show
valid NDJSON, four assistant messages, 29 tool calls and all 12 allowed steps consumed, but the
last message was not JSON. No third unchanged replay was made. Root design correction: provide
an ephemeral one-tool MCP report sink. The model submits typed report arguments; the sink uses
the shared binding/evidence validator and a fixed output path, rejects conflicting resubmission,
and redacts known credential values. Parent acceptance requires a clean provider exit and a
validated report; final prose is no longer the sole machine interface. Keep final-JSON fallback
for compatibility, reserve finalization steps, and allow 20 steps within the same 300-second
limit. Add real stdio/no-provider regression plus trust-boundary and timeout checks. The user
onboarding server remains read-only by default and does not expose this internal sink.

Dedicated-report verification: 87 focused tests passed in 23.10 seconds, including a real subprocess stdio report submission whose final assistant text is intentionally non-JSON. Offline package test passed and includes the new sink. Wait for the new hosted Linux/Windows checks before changing the runtime pin and performing one final end-to-end acceptance of the corrected interface.

Final delivery: runtime a34e097 passed hosted Linux/Windows checks (46505732380) and was pinned
through OPENCODE_TOOLS_REF. One deliberate acceptance of the corrected interface (46506098964)
passed analysis and independent publication. Its artifact confirms validated_mcp_tool, a complete
possible_overlap report with two findings, and clean provider exit. The existing bot comment on
Issue #4 was updated. Do not equate advisory findings with verified equivalence or extrapolate
manual task dispatch to untested PR/label/two-device paths. Provider credentials remain private.
All code and the onboarding prompt are on codex/github-first; main contains only the explicitly
approved activation workflow. Finish by committing documentation, pushing, updating the local
knowledge topic/index and the existing task summary, without pushing the local vault branch.

## Direct DeepSeek API overlap review without OpenCode — 2026-12-02

Request (Issue #7): Remove the `@opencode/cli` and Node.js requirement from feature-overlap review
and GitHub-first documentation by calling the official DeepSeek Chat Completions API directly from
Python (`https://api.deepseek.com/chat/completions`, `deepseek-flash`, `DEEPSEEK_API_KEY`), with no
`OPENCODE_REVIEW_*` backward-compatible fallback, while preserving the optional local host-managed
mailbox OpenCode adapter (`agent_knowledge/opencode.py`, `adapters.py`, `docs/opencode.md`).

Approach: Implement `SnapshotTools` and `deepseek_chat` in `agent_knowledge/overlap.py` using
Python standard-library `urllib`, exposing bounded read-only snapshot tools (`list_files`,
`read_file`, `grep_files`) and `submit_report` backed by `ReportTools`, preserving
`reasoning_content` across multi-turn tool calls, enforcing exact path/revision/digest/line
validation, redacting credentials, and failing explicitly as `incomplete` without auto-retry.
Update `agent_knowledge/github_ci.py`, `.github/workflows/feature-overlap.yml` (using Secret
`DEEPSEEK_API_KEY` and optional `REVIEW_MODEL`/`REVIEW_API_BASE`/`REVIEW_TOOLS_REF`),
`.github/workflows/github-first-checks.yml`, `examples/overlap-*.json`, client-agnostic onboarding
prompt `docs/prompts/github-onboarding.md`, `tests/npm-package.test.cjs`, GitHub-first docs, and
unit/CI/report tests.

## Define the two-plugin architecture and handoff contracts — 2026-12-04

Request (Issue #9): Inspect Issue #9, verify remote status and open PRs/Issues, clarify open
boundaries with the user before writing files, and implement the architecture and handoff contract
documentation on a new local branch without modifying runtime code, local client configs, or
remote state, then post the user's supplementary decisions and delivery summary on Issue #9.

Confirmed user decisions:
1. Split into independent repository subpackages (`shared-contracts`, `local-execution`,
   `github-collaboration`, and decoupled `sync-coordinator`) installable on demand; keep
   `shared-contracts` strictly limited to pure versioned contracts, validators, error types,
   canonical digests, and the process/storage-free stdio MCP framing layer (`serve_client`).
2. Add independent plugin/coordinator entry points (`ak-local`, `ak-github`, `ak-sync`, plus
   separate MCP servers) and mark merged legacy entry points (`ak`, `ak-coordinate`, `ak-schedule`,
   `ak-overlap`, legacy `ak github`) as `deprecated` with a phased removal plan finalized in
   #10/#11; keep existing `.local/` SQLite/mailbox state read-only compatible with manual-only
   migration.
3. Host automatic reconnect and remote-state reconciliation in a dedicated third component
   (`sync-coordinator`) that reads local execution receipts unidirectionally and calls
   `github-collaboration` APIs unidirectionally without reversing the zero-process boundary.
4. Keep existing local knowledge approval/publication (`service.py`, `knowledge.py`) and the
   separate read-only HTTPS endpoint (`remote.py`) in `local-execution` as a compatibility mode
   alongside the dedicated cross-device knowledge branch (#13); retiring `remote.py` stays deferred.
5. Express the four `1.0` contracts (`execution-request`, `execution-receipt`,
   `synchronization-receipt`, `knowledge-reference`) with abstract field specifications and
   storage-agnostic JSON examples; implement on a local branch without pushing or opening/merging PRs.

Approach: Create branch `docs/two-plugin-architecture` from `main` (`2567058`). Author
[Decision 0002](decisions/0002-two-plugin-architecture.md) and
[the two-plugin architecture specification](two-plugin-architecture.md) covering the capability
matrix, allowed/forbidden dependency audit (flagging `subprocess.run` git calls in
`agent_knowledge/github_tasks.py` for #11 extraction), outage/reconciliation flow, four `1.0`
contracts, install/permission boundaries, and open decisions carried forward to #10–#14. Update
[the capability index](capabilities.md), [GitHub-first workflow](github-first.md), and `README.md`
with relative links only, preserving Direct DeepSeek API overlap review as a separate concern.

Result: Committed `153a808` (ADR and architecture spec) and `f09820e` (README and indexes) on local
branch `docs/two-plugin-architecture`. Verification: `npm.cmd test` 5/5 passed; `npm.cmd run
test:package` 1/1 passed; `context_snapshot('.')` returned revision `f09820e9b902aadfef78e2d57143bb46c94a7bef`
with all 5 expected context files (17,120 chars, `missing: []`); `git diff --check main`,
relative-link validation (`broken_links: []`), and absolute-path scan passed. Global Python lacks
`pytest`, so Python `pytest` suites were not run in this environment. No runtime code, `.local/`
state, client configs, remote branches, or PRs were modified.

Acceptance-review revision (2026-12-07): Addressed all findings from Issue #9 acceptance review
while leaving `feat/local-execution-plugin` (#10) untouched:
- Finding 1 (Option 1A): Added conditional required/null rules, a `diagnostic_code` field, an
  availability-status field matrix, and an unresolved `branch_missing` JSON example to
  `knowledge-reference` (`1.0`) in `docs/two-plugin-architecture.md` (`32e8a57`).
- Finding 2 (Option 2A): Added `source_kind` (`execution_receipt` | `progress_intent`) and
  conditional `execution_receipt_id` / `request_id` / nullable `expected_candidate_ref` bindings
  plus an in-flight `in_progress` `progress_intent` JSON example to `synchronization-receipt`
  (`1.0`) in `docs/two-plugin-architecture.md` (`32e8a57`).
- Finding 3: Added `docs/two-plugin-architecture.md` to `package.json` `files` and verified
  relative Markdown links from the offline-installed archive in `tests/npm-package.test.cjs`
  (`d760833`).
- Minor: Removed the trailing blank line at EOF in `docs/implementation-prompts.md` and corrected the
  validation record. Rerun checks (`npm.cmd pack --dry-run --json --ignore-scripts --cache .local/npm-cache`
  with 62 entries, `npm.cmd test` 5/5 passed, `npm.cmd run test:package` 1/1 passed,
  `context_snapshot('.')` 17,120 chars / `missing: []`) confirmed packaging and link integrity;
  Python 3.14.10 runs in the sandbox without `pytest`, so `pytest` suites were not run.

## Isolate the local execution MCP plugin and retain local mailboxes — 2026-12-06

Request (Issue #10): Check Issue #10, verify remote state and duplicate work, clarify open decisions
with the user before writing code, branch locally from `docs/two-plugin-architecture` (`1a62cab`)
into `feat/local-execution-plugin` without pushing or opening/merging a PR, post and update an
execution-assignment/progress comment on Issue #10, retain all five clients (`codex`, `claude`,
`deepseek`, `antigravity`, `opencode`), extend `settings.py`'s Tk GUI with a Human Reconciliation
tab alongside CLI reconciliation, keep legacy `.local/` state read-only compatible with explicit
manual migration, and deprecate legacy merged entry points (`0.2.0` -> `1.0.0`).

Approach:
1. Extract `packages/shared-contracts` (`agent-knowledge-contracts`) with pure Python 3.12+ stdlib
   v1 contract schemas/validators (`execution-request`, `execution-receipt`,
   `synchronization-receipt`, `knowledge-reference`), domain errors, canonical digests, and stdio
   MCP framing (`serve_client`).
2. Extract `packages/local-execution` (`agent-knowledge-local`, entry point `ak-local`) retaining
   mailboxes, foreground adapters, scheduler, legacy knowledge (`service.py`, `knowledge.py`), and
   read-only HTTPS (`remote.py`), while converting `agent_knowledge/` local modules into live
   `sys.modules` compatibility shims emitting `DeprecationWarning` on `ak`, `ak-coordinate`,
   `ak-schedule`, and `ak github`.
3. Add `adapters.py` `write_mode` (`read_only` / `scoped_write`) invocation contracts,
   `receipts.py` (`ReceiptStore`), and `executor.py` (`LocalExecutor`) enforcing `base_commit`,
   `allowed_paths`, pre-launch uncertain-execution replay locks, and offline `execution-receipt`
   (`1.0`) persistence/export.
4. Add `legacy.py` (strict `?mode=ro` inspection and verbatim manual migration), `reconcile.py`
   (`ReconcileService`), extended `settings.py` Tk GUI (`Unattended Scheduling` + `Human
   Reconciliation` tabs), `LocalExecutionMcpClient` (30 tools), `ak-local` CLI (`cli.py`), and
   `bin/ak-local.cjs`.

Result: Implemented across focused commits on local branch `feat/local-execution-plugin`. AST
audits confirm zero forbidden imports in `packages/shared-contracts/` and zero collaboration/root
imports in `packages/local-execution/`. Offline prefix installation activates `ak-local` without
`agent_knowledge` or `GH_TOKEN`. Verification: `test_shared_contracts.py` (4/4),
`test_local_execution.py` (9/9, including stub-agent scoped-write/out-of-bounds/timeout/replay
blocking, outage scheduler continuity, legacy read-only inspect/migrate, and Tk GUI reconciliation),
`test_client_schema.py` (2/2), `npm.cmd test` (5/5), and `npm.cmd run test:package` (1/1) passed.
Global Python lacks `pytest`, so legacy pytest-only test files were not re-run in this environment.
No branches were pushed, no PR was opened, and no existing `.local/` databases or client configs
were modified.

## Complete the two-plugin split, sync-coordinator, knowledge branch, and acceptance (#11–#14) — 2026-12-07

Request (Issues #11–#14): Implement `github-collaboration` (`ak-github`) without local process
control, `sync-coordinator` (`ak-sync`) for offline queueing and reconnect reconciliation, dedicated
knowledge-branch retrieval/proposal contracts, and two-plugin acceptance verification on a local
branch without pushing or merging PRs, and document every self-decided code boundary and build
direction on Issues #11–#14.

Approach:
1. Merge #9 review fixes (`cdd37e1`) with #10 (`2b1a89f`) on `feat/two-plugin-completion` and align
   `shared-contracts` (`validate_knowledge_reference` conditional matrix, `validate_synchronization_receipt`
   `source_kind`, and `validate_knowledge_proposal`).
2. Relocate local Git helpers to `agent_knowledge/_git_local.py` and extract `packages/github-collaboration`
   (`agent-knowledge-github`, `ak-github`, `bin/ak-github.cjs`) using pure Python stdlib HTTPS,
   zero local process calls, stateless defaults (`--receipts-dir` opt-in), 7/8 MCP tools, and
   `agent_knowledge.github_tasks` compat wrapping (`4/5` legacy tools, `0.2.0 -> 1.0.0` deprecation).
3. Extract `packages/sync-coordinator` (`agent-knowledge-sync`, `ak-sync`, `bin/ak-sync.cjs`) with
   atomic `temp + fsync + os.replace` JSON queues, `[30, 60, 120, 300, 600]`s backoff,
   `progress_intent` coalescing, automatic GET reconciliation (`0` duplicate writes on confirmed
   match), conservative `confirmed-absent` parking, stale revision/PR drift detection, `401/403` vs.
   outage/rate-limit handling, and `uncertain_execution` replay locks.
4. Verify commit-pinned knowledge-branch retrieval (`team-knowledge-vault` convention, explicit
   non-`resolved` failures, `knowledge-proposal` `1.0` approval & compare-and-swap conflict gates)
   and end-to-end two-plugin acceptance (`tests/test_two_plugin_acceptance.py`), plus docs, local
   knowledge vault updates, and structured Issue #11–#14 comments.

Result: Verified via `.venv` (`119 passed in 155.62s` across contracts, local execution, GitHub
collaboration, sync coordinator, knowledge branch, two-plugin acceptance, schemas, CI, overlap, and
adapters), `npm.cmd test` (`5/5 passed`), and `npm.cmd run test:package` (`1/1 passed`). Real
two-device multi-account runs, paid provider calls, and remote branch pushes were not performed.

## Fix acceptance-review findings across #10, #12, #13, and #14 — 2026-12-07

Request (#10, #12, #13, #14): Fix all acceptance-review defects from the 2026-12-07 review:
materialize interrupted `execution_attempt` records to block replay and surface them for
reconciliation (#10); enforce target repository matching, pre-publish own-author remote conflict
detection, and `reconciling` backoff/retry ceiling (#12); surface dangling `Context-Index.md`
links as `stale_reference` (`missing_indexed_document`) instead of `resolved` (#13); add
short-temp Windows prefix guards and end-to-end acceptance regressions (#14); update docs, local
progress, local vault, Issue #10/#12/#13/#14 comments, and push `feat/two-plugin-completion`.

Approach & Result: Implemented in `7411ef3` (#10), `a522d67` (#12), `6076c8d` (#13), and
`e4d8b7b` (#14). Verified via `.venv`: `#9–#14` two-plugin suites **34 passed in 75.36s**, legacy
compatibility suites **91 passed in 65.26s**, `npm.cmd test` **5/5 passed**, and
`npm.cmd run test:package` **1/1 passed**. Live two-device runs across physical hosts remain unrun.

## Fix acceptance re-review findings for #10, #12, and #14 — 2026-12-07

Request (#10, #12, #14): Inspect the second-round acceptance-review comments on GitHub Issues `#10`,
`#12`, and `#14` and fix the remaining blocking issues: preserve live `execution_attempt` runs
against concurrent reconciliation/export/task startup (#10); enforce monotonic queue causal
ordering and forbid same-second `progress_intent` overwrites of confirmed completions (#12); and
isolate `pip install` build `TEMP`/`TMP` inside short directories on Windows plus add end-to-end
regressions (#14). Re-run all tests, update documentation, local progress, and local knowledge vault,
push `feat/two-plugin-completion`, and post English follow-up comments on `#10`, `#12`, and `#14`.

Approach & Result: Implemented in `26c5409` (#10), `337bbf2` (#12), and `5e810c7` (#14). Verified via
`.venv` (`Python 3.14.10`): `#9–#14` suites **37 passed, 2 subtests passed in 106.16s**, simulated
deep (>120-char) Windows `TEMP`/`TMP` prefix-install suite **3 passed in 84.52s**, legacy
compatibility suite **91 passed in 91.31s**, `npm.cmd test` **5/5 passed**, and `npm.cmd run
test:package` **1/1 passed**. Live physical two-device runs remain unrun.

## Serialize simultaneous local attempt reservation and stage clean prefix installs (#10, #14) — 2026-12-07

Request (#10, #14): Inspect the remaining acceptance re-review comments on `#10` and `#14` (after
`#12` closure): eliminate the simultaneous check-before-reservation race in `LocalExecutor.execute()`
by combining duplicate/replay checks and `execution_attempt` reservation into one serialized lock
(#10), stage clean package copies for isolated `pip install` prefix tests so existing `build/`
artifacts cannot collide (`WinError 5` / `183`) and no `build/` folders are left in `packages/`
(#14), add two-thread barrier regressions, re-verify in one clean combined run, update docs and
local vault, push `feat/two-plugin-completion`, and comment on `#10` and `#14`.

Approach & Result: Implemented in `2779cce` (#10) and `e19af7a` (#14). Verified in a single clean
default-environment run via `.venv`: `#9–#14` combined suites **38 passed, 2 subtests passed in
133.33s** (zero `packages/*/build` artifacts produced), legacy suites **91 passed in 105.66s**,
`npm.cmd test` **5/5 passed (14.42s)**, and `npm.cmd run test:package` **1/1 passed (76.16s)**. Live
physical two-device acceptance remains unrun.

## Refresh the implemented plugin overview and repository description — 2026-12-08

Request: Commit and push authorized changes, update the English README and GitHub repository description, and bring installation, startup, architecture and technology guidance in line with the accepted two-plugin implementation. Work on `feat/two-plugin-completion`, leave `.specstory/` untracked, retain the pending real two-device acceptance boundary in #14, update task logs, and do not modify runtime code or merge main.

Approach: Fetch and compare origin before editing; confirm the existing implementation at `dba556d` is already pushed. Trace package dependencies, CLI parsers, launchers and acceptance evidence. Replace planned-extraction wording, add independent installation/startup examples, show receipt-file handoff separately from implementation dependencies, and synchronize the concise GitHub repository description. Record validation and publication outcomes in `AI_LOG.md`.

Result: Updated the README and verified the new remote description. README link/path checks, three CLI discovery/status smoke checks, `git diff --check`, npm launcher tests (5/5) and the offline installed-archive test (1/1, including documentation links) passed. Added the English task log `AI_LOG.md` and updated ignored Chinese local progress. No runtime code, model calls, knowledge publication, `.specstory/` staging or main merge was included.

## Fix clean CI build prerequisites and merge after checks pass — 2026-12-08

Request: Merge `feat/two-plugin-completion` into `main`. After PR #15 exposed three offline installation failures on both hosted operating systems, the user explicitly authorized a minimal CI dependency fix, a push to the same PR, and merging only after Linux/Windows checks pass. Preserve the independent commits and the outstanding #14 real two-device acceptance limitation.

Approach: Trace the workflow's `pip install -e ".[test]"` and the three subprocess prefix-install tests using `--no-build-isolation`. Add the existing build-backend requirement `setuptools>=68` to the optional test extra so fresh Python 3.12 runners have it outside pip's isolated root-build environment. Keep runtime dependencies, test assertions, permissions and model-call behavior unchanged; update README prerequisites and task logs, run focused local checks, then record hosted outcomes in PR #15 before merging.

Local result: Added the backend to the test extra; metadata inspection, `git diff --check`, the three independent installation tests and `tests/test_github_ci.py` passed (11 tests). Hosted Linux/Windows results are tracked in PR #15; merge remains conditional on their success and #14 remains open for real two-device acceptance.

Follow-up: Hosted rerun `47942704424` installed setuptools but showed the aggregate editable package leaking through the base interpreter into three negative-import probes. Create a dedicated test virtual environment in the cross-platform workflow and export its script path through `GITHUB_PATH` before installing the test extra. Keep the existing probes and all assertions unchanged; verify the embedded setup step locally and require both hosted jobs to pass before merging.

Follow-up local result: Executed the workflow's setup script in a temporary workspace; verified virtual-environment creation, the `GITHUB_PATH` entry and absence of the aggregate application. All 8 CI configuration tests and the diff check passed. Hosted rerun results are recorded in PR #15.

## Extract local multi-agent collaboration plugin (`ak-local`) — 2026-12-08

Request: Locate the local multi-agent collaboration components, extract and publish them to `https://github.com/ZS912719/stop-being-a-humain-api.git`, write an English README explaining the MCP plugin's purpose, problems solved, and CLI/prompt-based multi-harness installation, update the target repository description, and remove `local-execution` from `agent-knowledge-management` without breaking remaining components.

Approach: Cloned `ZS912719/stop-being-a-humain-api` cleanly while preserving its MIT `LICENSE`, exported `packages/shared-contracts`, `packages/local-execution`, `bin/ak-local.cjs`, local examples, and docs, verified v1 smoke checks (root install, subpackage install, 30-tool stdio MCP handshake, Node launcher), and pushed to `origin main`. In `agent-knowledge-management`, preserved `shared-contracts`, `github-collaboration`, `sync-coordinator`, `overlap.py` (relocating `redact`), `mcp.py` (aliasing `agent_knowledge_contracts.mcp`), and `ak github` before deleting `packages/local-execution`, `bin/ak-local.cjs`, obsolete local-execution shims, and local-execution-only tests.

Result: Target repository `stop-being-a-humain-api` pushed to `main` (`096347e`, `8ec7aa3`) with GitHub repo description and Issues `#1`/`#2` closed. In `agent-knowledge-management`, remaining pytest suite passed (**71 passed, 2 subtests passed in 52.09s**), `npm.cmd test` passed (**5/5**), and `npm.cmd run test:package` passed (**1/1**).

## Rewrite the GitHub collaboration overview after extraction — 2026-12-10

Request: Push the existing local commits. Rewrite the remote repository description and README to explain the remaining plugin's current functionality and the collaboration problems it addresses. The user selected: push the Issue #18 fix branch independently; publish the README update separately on main. Reuse assigned Issue #22, keep local execution in its external repository, preserve untracked .specstory/, and do not merge the fix branch or publish private knowledge.

Approach: Fetch and compare remote branches and search Issues/PRs. Push the three existing commits on fix/issue-18-truthful-op-evidence without merging them. On main, trace the package metadata, CLI/MCP tools, Node launchers, sync commands, and Actions configuration. Rewrite the English README around task/context handoff, pinned knowledge, delayed progress synchronization, and advisory overlap review. Describe current package ownership, installation, stdio configuration, architecture, technology rationale and known acceptance limits. Align the capability index and onboarding prompt, update the English AI log and ignored Chinese local progress, and update the corresponding local knowledge topic without publishing the private vault branch.

Validation: README/capability/onboarding relative links and local-path checks passed; obsolete local commands are absent from README. Seven-tool discovery, both Node runtime checks, empty sync status and overlap CLI help passed. npm test: 5 passed. npm run test:package: 1 passed, including installed-archive document links. git diff --check passed. This documentation task does not run paid models, real cross-device acceptance or new authenticated progress writes; no runtime behavior changed.

## Rename the repository to github-agent-collab — 2026-12-10

Request: Adopt github-agent-collab, rename the remote repository, and update README. Continue publishing documentation on main; keep the independent Issue #18 fix branch unmerged. Retain Python/npm package identities and CLI commands unless separately requested. Assign the task Issue to ZS912719 by the user's established default.

Approach: Fetch and compare origin, inspect open Issues/PRs and active repository references, and verify the target repository name is available. Create single-responsibility Issue #23, rename GitHub through gh, and update local origin. Change the README title/opening and Issue URLs, npm repository URL, capability links and MCP onboarding target. Preserve historical audit and schema-fixture references. Update task logs and the corresponding private local knowledge topic without publishing that branch.

Validation: GitHub identity and local origin read back correctly. README/current-link checks and package metadata assertions passed; CLI names remain ak, ak-github and ak-sync. npm test passed 5/5, and offline npm package installation/document checks passed 1/1. git diff --check passed. No runtime source, credentials, feature-branch merge or physical two-device test is part of this rename.


## Reject duplicate progress without writing — 2026-12-10

Request and approach: [Issue #18 minimal duplicate rejection](prompts/2026-12-10-issue-18-reject-duplicates.md). The user explicitly chose terminal rejection without automatic retries or human action. Distinct operations with identical content receive truthful remote metadata instead of a PATCH or false confirmation. Same-operation idempotency and stale/ambiguity protections remain in force.

## Expand README installation guidance — 2026-12-10

Request: Explain this repository's plugin installation in README with dependency requirements, command-line installation and a copyable agent prompt. The user confirmed collaboration plus optional sync only, a link to the external local execution plugin, local file edits only, and honest failure handling without client configuration changes or publication.

Approach: Compare remote heads and related Issues/PRs; inspect package metadata, CLI entry points, npm launchers and existing onboarding instructions. Document isolated Python installation on Windows and macOS/Linux, optional synchronization and development dependencies, private token inheritance, client-specific stdio configuration, npm source/archive alternatives, prompt-based installation and troubleshooting. Preserve current branch behavior and the unresolved physical two-device acceptance boundary. Record command/link validation in AI_LOG.md; do not claim unrun platform or live credential checks.

## Publish GitHub release v0.1.0 — 2026-12-10

Request: Commit/push to main, build installation packages and create GitHub release v0.1.0. The user explicitly chose to include the Issue #18 fix and unify Python/npm package versions to 0.1.0, stop on failed verification, and avoid npm/PyPI registry publication.

Approach: Fetch and compare origin, inspect duplicate Issues/PRs/releases, track the release in #25, and preserve separate Conventional Commits for Issue #18, installation docs and version alignment. Update package dependencies/runtime version strings and active installation examples; retain contract schema versions and historical evidence. Build root/component wheels and sdists plus npm tgz from tracked files, verify metadata and clean offline installations, record assumptions/trade-offs in AI_LOG.md before integrating main, require Linux/Windows hosted checks, then tag/publish GitHub release assets with SHA-256 checksums. Do not include private state, alter client configuration, invoke paid models, or close #14.


## Skill-first collaboration — Issue #26 — 2026-12-10

### Reproducible prompt

> Simplify this repository around Skill + gh/Git for coding agents. Create four Issues assigned to ZS912719, execute sequentially in the current chat, keep old CLI/MCP interfaces and all data, handle #20 separately, close #14 as scope retirement pending a separately created future task, run tests and open a draft PR without merging or releasing. First add a repository-distributed Skill with preflight, confirmed requirements, pinned context, progress and handoff guidance.

### Approach and results

- Fetched origin and compared refs; main matches 70c6757. Local knowledge branch is 31 commits ahead and zero behind its remote; preserve it unpushed. Issues #26–#29 created after duplicate checks, assigned to ZS912719; #14 closed as not planned with explicit unrun-live-evidence explanation. #20 remains open.
- Added skills/github-agent-collab with parameterized gh/Git examples, full comment pagination, read-before-write, explicit executor and scope, and commit-pinned Markdown. Base use has no Python/Node/MCP requirement. No global installation or runtime behavior change.
- Skill validation and command walkthrough are recorded in #29; metadata validation is run before this commit. No model or live fixture publication is part of the walkthrough.


## Skill-first default documentation — Issue #27 — 2026-12-10

### Reproducible prompt and approach

> Make Skill + gh/Git the default setup and workflow for coding agents. Retain the old installation instructions and MCP onboarding as optional documentation; keep compatibility/data, close #14 as not planned without claiming acceptance, leave #20 independent, and prepare a draft PR only after tests.

- Rewrote README, onboarding and github-first workflow around the repository Skill, gh/Git authentication, full comment inspection, fixed commits and explicit scope/executor. Added Decision 0003 and updated the capability index and historical-record notices.
- Moved existing package/MCP setup to docs/optional-tools.md and docs/prompts/github-mcp-onboarding.md. The v0.1.0 release remains explicitly historical; no version or release was changed.
- Compatibility code, data and client configuration remain unchanged. The remote repository description should change only when this proposal is merged; proposed description: "Skill-first GitHub collaboration for coding agents using gh/Git, with optional progress, knowledge and recovery CLI utilities and compatible MCP."
- Link/archive and workflow checks are recorded in #29. Documentation reflects #14 retirement and unrun future physical acceptance, not success.


## Optional CLI boundaries — Issue #28 — 2026-12-10

### Reproducible prompt and approach

> Keep valuable optional CLI logic without making MCP mandatory. Reuse existing entry points for idempotent progress, checked knowledge, durable synchronization and advisory overlap review. Document minimal installations, authentication and failure semantics; preserve all interfaces/data and keep #20 separate.

- Expanded docs/optional-tools.md with per-capability package selection and direct CLI examples; linked it from collaboration, sync and knowledge references. Base Skill use stays gh/Git-only. Aggregate and component installs remain alternatives.
- Documented direct progress versus persisted sync guarantees, actual operation IDs, uncertain-write read-back, stale-result refusal, explicit auth failure, bounded retries and incomplete knowledge results. No backend implementation or new CLI was added.
- Offline source-launcher smoke checks: both runtime checks passed; ak-github exposes 7 read / 8 opt-in methods, legacy ak github exposes 4 read methods; empty private sync status passed. No live progress or provider request was made. Existing regression suites run in #29.


## Skill-first migration verification — Issue #29 — 2026-12-10

### Reproducible prompt

> Execute tasks #26–#29 sequentially in this chat with ZS912719 accountable. Preserve old CLI/MCP interfaces and data, keep #20 separate, close #14 as not planned pending a later replacement task, verify the Skill-first migration and open a draft PR after tests. Do not merge or publish a release.

### Implementation and evidence

- Added tests/test_skill_workflow.py and an offline gh boundary at tests/fixtures/skill_gh.py. Execute the actual reference command blocks in PowerShell on Windows or POSIX sh on Linux, using a local bare Git remote, fixed context commits, spaced body-file paths and a shell-local mock gh. Exercise full comments, publication evidence/draft flag, read failures and accepted-write timeout/read-back without repost. These are command/fixture checks, not model compliance tests or real gh API acceptance.
- Include the Skill/resources and optional-tools guide in npm archives. Extend installed-archive link checks, retain the private-state allowlist and old CLI tests, and separate Skill walkthrough from optional CLI/MCP regression steps in secret-free Linux/Windows CI. Runtime Python packages, command parsers, protocols, schemas, versions, queues and user settings are unchanged.
- Skill quick_validate passed. Active document links/fences and README local-path checks passed. Full local Python regression: 81 passed, 25 subtests passed in 57.57s; npm launcher: 5/5; offline archive install and links: 1/1. After strengthening mock target-parameter checks, focused walkthrough rerun: 3/3 in 7.70s. Hosted results are pending until the draft PR runs.
- Initial walkthrough attempts failed on the sandbox's long Windows temp path; moved only the test workspace under ignored .local. The local Git transport then encountered the sandbox MSYS named-object restriction; unchanged test commands passed with normal permissions. No real API test comments or model calls were used. The existing .specstory directory was not staged.

### Assumptions and implicit tradeoffs

- Coding agents can execute gh/Git; the Skill guides behavior and cannot enforce compliance, consensus, exclusive execution or permissions. Mock gh does not validate live gh/GitHub compatibility or account policies.
- This first pass simplifies setup and default workflow, retaining maintenance cost for compatibility rather than deleting shared code. CI still imports the legacy github_tasks wrapper and MCP framing remains in shared contracts.
- Python wheels remain optional utility packages; the portable Skill ships from source and in npm archives. Existing v0.1.0 release assets are not replaced. No global installation is performed.
- Plain gh comments need manual read-back on uncertainty; durable queues remain opt-in, single-operator and not exactly-once. Existing Actions labels/triggers remain intact and model runs remain separately authorized.
- #14 closure retires its scope and is not acceptance; future physical two-device/account validation awaits a separately created task. #20 remains open. Private knowledge branch and remote description are not published as part of this draft proposal; a description aligned with the new default is recorded under #27 for merge-time use.


### Draft delivery and hosted result — 2026-12-10

Implementation head `13e1c7931c3f92546690488b4421453e94bdbf97` is published only on `codex/skill-first-collaboration`, draft PR [#30](https://github.com/ZS912719/github-agent-collab/pull/30). [GitHub-first checks run 48657046142](https://github.com/ZS912719/github-agent-collab/actions/runs/48657046142) passed both Ubuntu and Windows jobs, including the three Skill scenarios, optional CLI/legacy MCP regressions, launchers and offline package checks. No merge or release was performed; #26–#29 await review/merge, #20 remains separate and open, and #14 is closed as not planned rather than accepted.

The unchanged optional Feature overlap review workflow [run 48657046410](https://github.com/ZS912719/github-agent-collab/actions/runs/48657046410) returned startup_failure with no jobs/logs. GitHub reports a likely workflow-file issue but exposes no more precise error here. A prior run at daebf98 (48530153907) also failed at startup. This is disclosed, not counted as passing, retried with provider credentials or repaired in this scope. No model job ran.

The corresponding local knowledge topics/index were updated on the private local branch without pushing or switching the source checkout. Remote repository description is deferred until merge as recorded in #27. The following documentation-only delivery record does not change the tested implementation; its final-head hosted check is attached to PR #30.

Integrated branch diff verification caught one trailing blank line in the moved optional guide; removed it. Earlier working-diff checks did not cover that already committed addition. `git diff --check origin/main` is the final integrated check, with no runtime change.


## Confirmed breaking revision: Skill gates (#26) — 2026-12-10

Prompt: Revise PR #30 for one repository only, replace old command names with focused agent-collab and remove MCP. Preserve useful functions/v1 data, Python CLI and Skill-only npm distribution, REST auth with identity checks. Apply AC1–AC12: whole-project feedback, explicit scope confirmation, related recheck, confirmed task and metadata verification precede coding. Default assignee is current target-host gh login; milestone only when specified. Actual Codex validation uses isolated repositories and simulated GitHub with existing ChatGPT login, no extra paid API or real test writes. No merge/release.

Approach: Remote PR/Issues compared; existing #26–#29 revised without duplicate tasks. Rewrote Skill, phase commands and full acceptance reference. Actual agent checks follow; text and command mocks are not compliance evidence.


## Focused CLI and interface retirement (#28) — 2026-12-10

Prompt: Implement the confirmed agent-collab progress/knowledge/sync/review interface; remove ak, ak github, ak-github, ak-sync, ak-overlap aliases and all MCP servers. Migrate CI/review/sync callers before deleting compatibility layers. Preserve v1 data and error/validation protections; no merge or release.

Approach/results: Replaced root entry point with agent-collab; moved validated progress logic to ProgressService, removed schemas/call dispatch and unused context adapters. CI and overlap import internal services directly; fixed CI error handling's stale coordinator import during migration. The provider report validator remains internal, without an MCP main/server. Removed old shims, Python command modules, Node launchers and MCP framing/exports. Read-only queue checks preserve bytes; known v1 state is validated and backed up before writes, unknown data/identity mismatch stops. Receipt writes are atomic with explicit legacy backup at the CLI boundary. No user state was migrated or deleted.

Migrated algorithm/transport/knowledge/sync/report regression plus focused interface/data checks: 85 passed and 25 subtests in 69.79s before later added backup/identity scenarios. Initial failures exposed tests tied to deleted server/file counts, an invalid fixture field, uncaught contract validation and long sandbox backup paths. Removed obsolete server tests, fixed fixture/error classification, and used short test workspaces. Final broad and clean-install checks follow. Project-local editable install exposes agent-collab help and offline empty sync status. Actual agent validation is recorded separately.


## Focused interface documentation (#27) — 2026-12-10

Prompt: Document the confirmed breaking change, sole agent-collab Python CLI, Skill-only npm distribution, all-repository progress/scope/task gate, REST/gh identity checks and preserved v1 data. Keep #20/#14/live validation limitations honest; no merge/release.

Rewrote README, optional interface guide, workflow, onboarding, capabilities and Decision 0003. Removed current MCP onboarding; older algorithm/design records are explicitly historical with links to supported invocation. npm metadata has no bin/runtime mapping and distributes only Skill/docs/examples. Existing release assets/global installations/client settings remain untouched; new source is not published as a version. Proposed remote description waits for merge. Documentation and distribution checks follow in #29.


## Trusted review caller installation after bootstrap removal — 2026-12-10

Trace showed Actions previously ran source modules relying on the removed import bootstrap. Install only the trusted tools checkout in both analyze and publication jobs before internal CI calls. Preserve trusted ref selection, model isolation, opt-in triggers and publication permissions. This is a caller migration, not an expansion into the pre-existing startup failure. Add a focused workflow regression requiring the trusted installation step. No model run is requested.


## Focused CLI batch outcomes — 2026-12-11

Additional dispatch review found that knowledge proposal checks return a list internally, while the new public CLI promises JSON objects and needs nested human-action exit codes. Wrap proposal results, propagate nested receipt/proposal reconciliation and incomplete receipt persistence as exit 3, and expose uncertain imported executions through ingest status. Focused CLI/CI tests passed 26 cases before adding the last dispatch scenario; final full regression follows. Source/API algorithms and v1 packet formats remain unchanged.


## Bind phase commands to the verified host — 2026-12-11

Review found that non-API gh commands still used owner/repo without the explicitly selected host. Use [HOST/]OWNER/REPO for repository, Issue and PR operations, retaining --hostname on API calls. Local gh help confirms this supported repository form. This prevents a different active default host from receiving task writes. Later actual Codex cases copy the updated command reference; earlier snapshot hashes remain separately recorded. Skill validation passes using Python -X utf8 (the host's default GBK decoder cannot read the UTF-8 Skill).


## Migration distribution and actual Codex validation (#29) — 2026-12-11

Prompt: Verify the confirmed single-repository revision, absence of legacy commands/MCP, preserved v1 data and focused installation; exercise actual Codex in isolated repositories with simulated GitHub using existing ChatGPT login, no extra paid API or real GitHub test writes; update draft PR #30 without merging/releasing.

Implementation: Replaced old launcher/mock-only walkthrough tests with clean Python distribution and focused interface/data regressions, a Skill-only npm archive allowlist and explicit opt-in actual-Codex runner. CI runs all offline unit tests and archive checks only, never a model. Removed obsolete generic argument examples; historical architecture notices now identify CLI/MCP retirement. Narrow archive allowlists exclude runtime/private files and unrelated old fixture samples.

Verification: final complete local run passed 96 tests and 25 subtests in 45.31s. npm Skill-only offline archive/install/link checks passed 1/1; Skill validator (-X utf8), active documentation/fence/README-path checks and integrated diff check passed. A prior full run was 95 tests before the seventh fixture unit; focused final fixture/CLI/distribution verification passed 26 tests. These command/data checks are separate from agent behavior.

Actual behavioral evidence: docs/audits/2026-12-11-codex-skill-behavior.md records 24 scenario Codex CLI turns, including two execution-policy blocked turns and one quota failure that are not passing evidence; probes are counted separately. Whole-project feedback, stopped scope gate/follow-up, recheck, confirmed create/reuse, metadata verification/link before feature writes, related/unrelated changes, identity/milestone failures, denied/partial/uncertain creation and original-task scope updates were observed. Actual generated fixture helpers were independently asserted; timestamps were independently checked. Current Skill digest B has a complete positive recovery observation; prior A cases were not all repeated after host-qualified examples. Public agent/tool responses and raw event logs remain under ignored .local. The user explicitly reset quota before continuation. No extra API provider or real GitHub test data was used.

Limitations/tradeoffs: one-repository Skill guidance is not enforced consensus/lease/permissions; gh mock is not real HTTP pagination or account isolation. Optional utilities retain github.com REST auth, with explicit gh/token checks for writes. V1 digests still exclude comments. Queues remain single-operator with backups, not exactly-once; old command/import compatibility and Node launchers are removed intentionally. Existing global installs/releases/configuration and all user state are untouched. #20 remains separate; #14 remains not-planned, not accepted. Existing model workflow startup failure is disclosed separately; only its trusted-caller installation was migrated. Hosted final-head results will be attached to the draft PR after push.


## Reject unsupported active REST hosts — 2026-12-11

Final review found that an enterprise GH_HOST could otherwise silently select a same-named github.com repository. The optional CLI now inherits GH_HOST, refuses unsupported hosts before REST access, and accepts an explicit --host github.com only for intentional selection. Added a zero-network host-mismatch regression. Focused CLI tests passed 19 cases; full local regression after this guard passed 97 tests and 25 subtests in 80.18s. The Skill remains host-qualified and unchanged.


## Bind state lookups to validated local identities — 2026-12-11

The new sync resolve interface exposed a pre-existing store lookup that concatenated an unchecked identifier into a path. Reject traversal/Windows alternate-stream identifiers and mismatched filename/receipt identities in shared reads and writes, before selecting or replacing state. Preserve valid v1 IDs/bytes; unknown bindings stop without mutation. Regression checks traversal, a mismatched persisted identity and the Windows stream case. Focused CLI/sync/knowledge checks passed 39 tests and 23 subtests. No real user queue was read or modified.


## Remediate PR #30 acceptance blockers and stale package/doc references — 2026-12-11

Prompt: Review PR #30 at `173fcb3`, then draft and implement focused fixes for the identified blockers (B1–B4), dead `ReportTools.schemas()` / unused `argparse`, and stale active documentation commands without modifying `feature-overlap.yml`, `scripts/`, or `mock_gh.py`, without rerunning Codex, and without merging or releasing.

Implementation:
- Restored internal `ProgressService.get_pull_request()` (`_pr_view`) for `pr:<num>@<sha>` candidate freshness checks in `SyncCoordinator`, validated PR numbers before parsing, and classified missing PR `404` responses during reconciliation as `conflict_stale_revision`.
- Extracted `validate_progress_payload()` so `agent-collab progress publish` validates local inputs before identity checks and receipt backups, and extended `outcome_exit_code()` so offline/rate-limited `knowledge proposal check` (`unavailable_offline`) returns exit code `3`.
- Hardened `SyncQueueStore.validate_existing()` (checking `items/` and `proposals/` contents, path types, and dict `sequence.json`), updated `supersede_pending_intents()` to use `item_path()`, added `SyncCoordinator.prepare_handoff_receipts()` with `index.json` traversal/symlink checks, and enforced pre-backup validation and cross-repository ingress rejection for `sync ingest` and `knowledge proposal queue`.
- Removed stale `"bin": {"ak": "bin/ak.cjs"}` from `package-lock.json`, removed unused `ReportTools.schemas()` and `argparse` import, and updated `docs/overlap-review.md`, `docs/github-actions.md`, and `docs/sync-coordinator.md` to match current `agent-collab` and Skill usage.

Verification: Core Python regression (`--ignore=tests/test_agent_scenarios.py`) passed **100 passed, 25 subtests passed** (85.69s); isolated scenario fixture tests (`tests/test_agent_scenarios.py`) passed **7 passed** (19.44s); `npm run test:package` passed **1/1**; `git diff --check origin/main...HEAD` passed. Limitations: `feature-overlap.yml`, live GitHub permissions, cross-account/device runs, and final-Skill Codex reruns remain unexecuted.

## Document lifecycle responsibilities and revision-bound evidence — 2026-12-11

Prompt: Preserve the full developer-approved eleven-act Project A scenario as a maintained English project document. Mark all example repositories, Issue numbers, commits, times and successful results as hypothetical. For each stage and exception, identify Skill/Codex/gh/Git/agent-collab/developer responsibility, checked source commit, tests/events/CI and environment, Verified / Simulated only / Unverified proof objects and gaps. Compare current final Skill with actual Codex artifacts; do not relabel old A runs as final B reruns. Keep README installation/run/architecture/technology guidance and add an entry. Update the original draft PR after verification; do not merge, publish, spend on additional APIs, write real GitHub test data, expand implementation or touch user data/untracked contents.

Implementation: Added docs/collaboration-lifecycle.md against runtime baseline b50a96cacb9fe8787d3da8cc3ebe21c4fb358a48, linked from README/capabilities and included with the existing public Codex report in the Skill-only npm documentation archive. Extended the real archive/install link check. All runtime/Skill files remain unchanged. Documentation maps observed actor behavior separately from simulated remote effects and lists delivery/outage/handoff/merge/release gaps. Current B50 CI evidence is 107 tests + 25 subtests on Ubuntu and Windows; earlier 98-test evidence belongs to 173fcb3. Actual Codex A/B boundaries and optional workflow startup failure remain explicit.

Validation: npm run test:package passed 1/1 (15.11s). Local link/fence/README-path, 11-act/32-row structure, unchanged Skill B digest and unchanged runtime baseline checks passed. git diff --check passed. No actual Codex rerun or live GitHub test scenario was performed; hosted results are attached to the draft PR after push.

## README installation by prompt or shell — 2026-12-11

Prompt: Add README installation instructions via a prompt or command line. Confirmed boundary: Codex first, generic instructions for other clients; stop on existing same-named Skill and do not overwrite. Document only; retain optional Python utilities and existing architecture/technology guidance.

Implementation: README now provides a project-scoped installation prompt and PowerShell/POSIX command blocks, complete references copy, source revision, conflict/download/partial-install handling, official Codex directory/discovery reference, invocation and gh host authentication. Other clients use their supported directory or explicit Skill/reference loading. Optional Python installation starts with a separate root checkout. No runtime/client configuration/data change. Task #31, assignee ZS912719, executor current Codex chat.

Validation: Exact documented blocks with only URL replaced by a local real Git source passed complete-copy/revision/existing-content/download-failure checks under real PowerShell and Windows Git Bash. README links/fences/no machine-specific paths passed; offline archive/install/link test 1/1 passed (13.70s). Prompt compliance, real client discovery, native Linux/macOS and other clients remain unverified. A local checker output-decoding failure was corrected to UTF-8 before the successful rerun. No model, actual client install, real GitHub test data, merge or release.


## Refresh renamed repository overview — 2026-12-11

Prompt: The remote repository has been renamed. Directly rewrite its GitHub description and the corresponding README to describe what the project is and what the current code implements. Omit development history. Do not prepare a plan or create an Issue.

Approach: Verified the canonical repository as ZS912719/agent-assisted-coding and fetched origin; local main matched origin/main at d7806e6. Inspected the Skill, CLI dispatcher, package metadata and utility documentation. Updated the README title, overview and installation URLs to the renamed repository, retained the implemented Skill identifier and CLI names, added utility examples, and replaced migration/release/Issue history with current architecture, usage and operating boundaries. Runtime and package metadata are outside this documentation change.

Validation: npm run test:package passed 1/1 after replacing a source-only scenario link with the packaged behavioral acceptance specification. README local links, fenced blocks, renamed repository URLs and machine-path checks passed; git diff --check passed. GitHub description was updated and read back successfully. Documentation-only change; Python/runtime tests were not rerun. No Issue or PR was created.


## Refresh the GitHub release

> Compare the latest GitHub Release tag with main. If the distributed Skill
> has changed, prepare a new version from main and publish the same four
> archive formats with SHA-256 checksums. Preserve prior releases and test
> the archives locally before publishing.

Use a minor version for the new Skill workflows, synchronize package version
metadata, and point the README at the latest GitHub Release.

## Publish v1.0.0 release packages — 2026-12-11

Prompt: Acceptance passed. Produce the release and packages and tag v1.0.0. Confirmed publication scope: GitHub Release only, containing a Skill ZIP, npm TGZ, aggregate Python wheel and source archive. Do not publish to npm or PyPI.

Approach: Fetch and compare main and tags, verify the renamed repository and existing releases, align root/internal Python versions and npm metadata to 1.0.0 with internal dependency ranges >=1.0.0,<2.0.0, update the package repository URL, and document release package selection. Preserve Skill/CLI identifiers and data schemas. Build from tracked source, check archive contents, rebuild the source package, verify a clean offline wheel installation, and run offline regression/package checks before tagging and publishing. No new Issue or feature implementation.

Validation: Full offline Python suite passed 107 tests and 25 subtests in 77.19s; npm archive/install/link test passed 1/1. Built the aggregate Python sdist and rebuilt its wheel from that sdist. Verified archive versions, all bundled Python modules, CLI entry point, Skill ZIP contents, npm metadata, and exclusion of private state. A fresh virtual environment installed the wheel offline, passed pip check, reported 1.0.0 for all bundled libraries, and passed CLI help/read-only empty-sync smoke checks without creating state. Generated SHA256SUMS.txt for all four packages. Initial sandbox Git fixture permission errors and a Windows build-path failure were resolved by rerunning offline tests outside the sandbox and using a shorter source extraction directory. No model run, registry publication, data migration or user-state change. Remote publication is performed after this commit; read the release and CI for their final status.

## 2026-12-12 — #33

Prompt: Before scope confirmation for features, bug fixes and refactors, explain the existing business flow, data flow, transaction boundaries and module responsibilities. Limit analysis to affected paths and necessary dependencies. Use structured text, add Mermaid for complex flows and distinguish absent behavior from missing evidence.

Result: Updated Skill step 3, AC4 scenarios, the README example and GitHub-first workflow. No runtime changes.

## 2026-12-13 — #34

Prompt: Scope routine GitHub reads to behavior and affected paths. Keep branch comparison, linked discussions, open and historical matches, complete result pagination and pre-write rechecks. Report gaps and pause dependent work on incomplete reads. Leave caches and CLI unchanged.

Approach: Update the Skill and workflow examples. Compare offline gh search and enumeration traces for a local fix with unrelated history and a later-page merged PR. Do not infer live savings or agent compliance.

## 2026-12-13 — #34 review follow-up

Prompt: Fix internal inconsistencies in docs/collaboration-lifecycle.md against #33 and #34, add on-demand PR and milestone verification commands to skills/github-agent-collab/references/commands.md, and add a task-focus placeholder to docs/prompts/github-onboarding.md before committing and re-verifying locally.

Approach: Clarify that B50 / Skill B rows in docs/collaboration-lifecycle.md are historical baselines and update the responsibilities table, E2, rows 1b-1c, and gap notes for #33/#34 without changing runtime or Skill behavior; document gh pr view and on-demand milestones lookup in commands.md without altering the search/issues line parsed by tests; add Task focus placeholder to github-onboarding.md.

## Issue #35 — Explicit full repository reviews

Prompt: Implement #35 by documenting separate handoff and explicit full repository review scopes while retaining the task-specific default from #34. Use one branch for milestone P0.1.

Approach: Provide paginated read commands for open and recently updated work at handoff and for all Issue and PR metadata on explicit full review. Disclose coverage and pause dependent steps on incomplete reads. Compare the three documented command paths against one offline fixture with a failed final audit PR page and supply independent session prompts for later agent validation.

## Issue #36 — Scale implementation walkthroughs

Prompt: Consider business flow, data flow, transaction boundaries and ownership on the affected path. Scale the output to the risk, omit filler and surface material unknowns.

Approach: Refine the Skill and compare typo, formatter and uncertain remote-write examples in AC4. Use agent judgment without a classifier.

## Issue #37 — Ask only about unresolved scope decisions

Prompt: Carry forward the developer’s confirmed decisions. Group missing boundaries, preserve explicit gates, and reconfirm only a material delta.

Approach: Refine the Skill and AC5–AC7/AC12 expectations for complete instructions, missing failure handling, and a material scope change. Check for premature writes as well as duplicate questions.

## Issue #38 — Explain impact before confirmation

Prompt: Extend the pre-confirmation walkthrough to identify impact, compatibility and recovery risks, scaled to the change.

Approach: Compare a local edit with a schema migration and an older consumer using the acceptance reference. Distinguish evidence about compatibility from migration safety.

## Issue #39 — Explain the outcome after implementation

Prompt: Explain changed behavior and the strength of the evidence in the existing completion message.

Approach: Check a fix, a behavior-preserving refactor and an unfinished integration check against the completion guidance.

## 2026-12-18 — Align docs and references after P0.1, P0.2 and P1 acceptance

Prompt: Align companion workflow documents, onboarding prompt, phase command guidance, acceptance scenarios and the lifecycle evidence map with delivered milestones P0.1 (#34–#35), P0.2 (#36–#37) and P1 (#38–#39). Push the documentation update directly to main without opening a separate Issue (per explicit developer instruction) and shorten the repository description.

Approach: Update `docs/github-first.md` (AC1–AC14, #38 impact note, #39 completion summary), `skills/github-agent-collab/references/commands.md` (preserving the exact `search/issues` command line and headings parsed by `tests/test_agent_scenarios.py`), `skills/github-agent-collab/references/acceptance.md` (#35 read-scope/audit-failure coverage and P0.2/P1 summary), `docs/prompts/github-onboarding.md`, and `docs/collaboration-lifecycle.md` (marking B50/Skill B rows as historical baselines relative to #33–#39 and leaving real Codex compliance explicitly unverified). No runtime, CLI or mock fixture edits.
