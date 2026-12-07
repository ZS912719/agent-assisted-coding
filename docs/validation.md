# Validation status — 2026-12-07

## Atomic attempt reservation & clean prefix-install staging (`#10`, `#14`) — 2026-12-07

Addressed the remaining findings from the latest acceptance re-review on branch
`feat/two-plugin-completion` (following Issue `#12` acceptance & closure):
- **#10 (`2779cce`)**: Serialized same-process threads via per-store `threading.Lock` inside
  `workstation_lock()` (`locking.py`) and added atomic `@serialized`
  `ReceiptStore.reserve_attempt(request, attempt_meta)` (`receipts.py`) executing orphan
  materialization, unresolved-receipt check, active-attempt check, replay check, request
  persistence, `_ACTIVE_ATTEMPTS` registration, and `execution_attempt` insertion under one
  workstation lock before any runner launch (`executor.py`). Added two-thread barrier regressions
  for simultaneous identical-`request_id` and same-Issue calls (1 launch, 1 `completed`, 1
  `Conflict`).
- **#14 (`e19af7a`)**: Isolated `pip install` sources across `tests/test_local_execution.py`,
  `tests/test_github_collaboration.py`, and `tests/test_two_plugin_acceptance.py` by staging clean
  copies (excluding `build/`, `dist/`, `*.egg-info`, `__pycache__`) alongside per-run `TEMP`/`TMP`/
  `TMPDIR`, preventing `WinError 5` / `183` build-directory collisions and leaving zero `build/`
  artifacts in `packages/`. Added an end-to-end two-thread simultaneous-start barrier regression.

Verified via `.venv` (`Python 3.14.10`, `pytest 9.2.0`, default environment, single combined run):
- `#9–#14` two-plugin combined suite (`test_shared_contracts.py` 4, `test_local_execution.py` 12,
  `test_github_collaboration.py` 5, `test_sync_coordinator.py` 9 + 2 subtests,
  `test_knowledge_branch.py` 4, `test_two_plugin_acceptance.py` 4): **38 passed, 2 subtests passed
  in 133.33 seconds** (single clean run, zero failures, zero `packages/*/build` created).
- Legacy compatibility regression (`test_client_schema.py`, `test_github_tasks.py`,
  `test_github_ci.py`, `test_overlap.py`, `test_overlap_report.py`, `test_adapters.py`):
  **91 passed in 105.66 seconds**.
- `npm.cmd test`: **5/5 passed in 14.42 seconds**; `npm.cmd run test:package`: **1/1 passed in
  76.16 seconds**.
- Real physical two-device collaboration (same-account and independent-account GitHub runs),
  real paid model invocations, hosted GitHub Actions runs, and pushing `team-knowledge-vault`
  remain explicitly unrun and must be executed separately before final `#14` sign-off.

## Acceptance re-review fixes (`#10`, `#12`, `#14`) — 2026-12-07

Addressed all three blocking findings from the second acceptance review on branch
`feat/two-plugin-completion`:
- **#10 (`26c5409`)**: `LocalExecutor.execute()` and `ReceiptStore` now track live active execution
  attempts via an in-process registry (`_ACTIVE_ATTEMPTS`) with `try/finally` cleanup plus
  persisted `owner_pid` / `owner_process_identity` liveness checks (`is_attempt_live()`). Concurrent
  `ReconcileService.list_pending()`, `export_handoff()`, and unrelated task startups no longer turn
  live child subprocesses into `uncertain_execution`, duplicate launches for the same issue/request
  are blocked with `Conflict`, and interrupted/dead-owner attempts still materialize cleanly.
- **#12 (`337bbf2`)**: `SyncQueueStore` assigns a strictly monotonic positive integer `sequence`
  (`sequence.json`) and sorts `list_records()` by `(sequence, created_at, sync_id)`.
  `ingest_handoff_dir()` supersedes strictly older pending/offline `progress_intent` entries for the
  same Issue, and `_is_known_earlier_confirmed()` requires strict causal precedence (`other.sequence <
  record.sequence`, or `<` on timestamps only if unsequenced — never `<=`) and forbids a
  `progress_intent` from overwriting a confirmed `execution_receipt`.
- **#14 (`5e810c7`)**: Isolated `pip install` subprocess `TEMP`, `TMP`, and `TMPDIR` inside short
  `_short_temp_dir()` build directories across `tests/test_local_execution.py`,
  `tests/test_github_collaboration.py`, and `tests/test_two_plugin_acceptance.py`, and added
  end-to-end live-attempt and same-second reverse-ID sync-order acceptance regressions.

Verified via `.venv` (`Python 3.14.10`, `pytest 9.2.0`):
- `#9–#14` two-plugin suites (`test_shared_contracts.py` 4, `test_local_execution.py` 11,
  `test_github_collaboration.py` 5, `test_sync_coordinator.py` 9 + 2 subtests,
  `test_knowledge_branch.py` 4, `test_two_plugin_acceptance.py` 4): **37 passed, 2 subtests passed in
  106.16 seconds**.
- Simulated deep (>120-character) Windows `TEMP`/`TMP` verification across the three standalone
  `--prefix` installation tests: **3 passed in 84.52 seconds** (temporary simulation directory removed
  afterwards).
- Legacy compatibility regression (`test_client_schema.py`, `test_github_tasks.py`,
  `test_github_ci.py`, `test_overlap.py`, `test_overlap_report.py`, `test_adapters.py`):
  **91 passed in 91.31 seconds**.
- `npm.cmd test`: **5/5 passed in 11.55 seconds**; `npm.cmd run test:package`: **1/1 passed in
  60.52 seconds**.
- Real two-device execution across separate physical machines, independent-account GitHub tokens,
  and live model provider runs remain unrun and require separate physical validation.

## Acceptance-review fixes (`#10`, `#12`, `#13`, `#14`) — 2026-12-07

Addressed all blocking findings from the 2026-12-07 acceptance reviews on local branch
`feat/two-plugin-completion`:
- **#10**: `ReceiptStore.materialize_unfinished_attempts()` converts interrupted `prepared`/`launched`
  `execution_attempt` records into `uncertain_execution` receipts before launch, reconciliation, or
  export, blocking automatic replay (`7411ef3`).
- **#12**: `SyncCoordinator` enforces `intended_target.repository` matching before publish and
  reconciliation, checks remote own-author comments to refuse overwriting newer/external results,
  and applies `next_retry_at` backoff + `max_attempts` escalation to `reconciling` reads (`a522d67`).
- **#13**: `fetch_knowledge_reference()` returns `availability_status: "stale_reference"` with
  `diagnostic_code: "missing_indexed_document"` when `Context-Index.md` contains dangling links
  (`6076c8d`).
- **#14**: Added short-temp prefix guards on Windows and end-to-end regression tests (`e4d8b7b`).

Verified via `.venv` (`Python 3.14.10`, `pytest 9.2.0`):
- `#9–#14` two-plugin suites (`test_shared_contracts.py` 4, `test_local_execution.py` 10,
  `test_github_collaboration.py` 5, `test_sync_coordinator.py` 8, `test_knowledge_branch.py` 4,
  `test_two_plugin_acceptance.py` 3): **34 passed in 75.36 seconds**.
- Legacy compatibility regression (`test_client_schema.py`, `test_github_tasks.py`,
  `test_github_ci.py`, `test_overlap.py`, `test_overlap_report.py`, `test_adapters.py`):
  **91 passed in 65.26 seconds**.
- `npm.cmd test`: **5/5 passed**; `npm.cmd run test:package`: **1/1 passed**.

## Two-plugin completion (`#11`–`#14`) — 2026-12-07

Branched `feat/two-plugin-completion` from `feat/local-execution-plugin` (`2b1a89f`) and merged
`docs/two-plugin-architecture` (`cdd37e1`). Extracted `packages/github-collaboration` (`ak-github`)
and `packages/sync-coordinator` (`ak-sync`), relocated local Git snapshot helpers into
`agent_knowledge/_git_local.py`, implemented commit-pinned process-free knowledge-branch retrieval
and `knowledge-proposal` (`1.0`) gating, and added the end-to-end two-plugin acceptance suite.

Verified via `.venv` (`Python 3.14.10`, `pytest 9.2.0`):
- Combined Python suite (`test_shared_contracts.py`, `test_local_execution.py`,
  `test_github_collaboration.py`, `test_sync_coordinator.py`, `test_knowledge_branch.py`,
  `test_two_plugin_acceptance.py`, `test_client_schema.py`, `test_github_tasks.py`,
  `test_github_ci.py`, `test_overlap.py`, `test_overlap_report.py`, `test_adapters.py`):
  **119 passed in 155.62 seconds**.
- `npm.cmd test`: **5/5 passed** (`ak`, `ak-local`, `ak-github`, `ak-sync` launchers).
- `npm.cmd run test:package`: **1/1 passed** (offline packed archive install and discovery).

See [two-plugin acceptance](two-plugin-acceptance.md) for the full matrix, proved/not-proved
boundaries, unrun live checks (real two-device, multi-account, paid LLM providers, hosted Actions),
and pre-merge assumptions/trade-offs.

## Host-managed two-device discovery preparation — 2026-11-30

Fetched origin before implementation and compared the clean checkout with the newer development
branch. Local main fast-forwarded from f516715 to 0ac8991; new work is on codex/two-device-mcp.
The optional read-only HTTPS transport exposes exactly server_info/search/impact and leaves the
existing stdio, managed mutations and local scheduler policies unchanged. See
[setup and second-device acceptance](two-device-test.md).

Final focused regression: **26 passed, two PostgreSQL skips in 28.03 seconds** across remote,
transport and client-schema tests. Coverage includes actual concurrent HTTP reads, TLS and IP
certificate validation, generated handoff consumed by real Node, protocol fallback, initialization,
notification 202, GET/DELETE 405, fixed token identity, denied operators/mutations/wrong spaces,
revoked space access, private-document and pending-candidate isolation, malformed JSON-RPC,
Origin/Host/auth/protocol/content-type/Accept/framing/size validation and original stdio behavior.
New roots are made private before credentials and TLS keys are created. Preparation refuses to
overwrite a destination and keeps client files free of host keys/state. npm launcher: **5 passed**;
offline archive installation: **1 passed**, including the new module, probe asset and guide.
The full scheduler/model suite was not rerun because shared mutation and scheduler code was not
changed. PostgreSQL remains unverified without a dedicated test DSN.

The restricted environment denied loopback socket connections (WinError 10013); final real-network
tests ran outside that sandbox. An initial OpenSSL preparation failure was corrected by writing
an explicit minimal OpenSSL configuration, avoiding installation-specific default config paths.
The final integration uses automatically allocated test listener ports rather than a fixed port.

A fresh ignored two-device-test-20261130 session owns an empty test space and separate knowledge
repository. The actual listener was started on the workstation's WLAN IPv4 address, with TLS,
an IP-bound 14-day certificate and a random bearer token. Host-only Node probe verified transport,
the instance marker, three tools, accepted-head search, unauthenticated denial and write denial.
The MCP SDK bundled with installed Harness also connected with NODE_EXTRA_CA_CERTS, automatically
negotiated 2025-06-18, listed the same tools and called server_info successfully. These are actual
host-side HTTPS/SDK checks, **not second-device Harness acceptance or model execution**. Calls to
provider models: **zero**. Existing client profiles, provider credentials, historical state,
schedulers and accepted knowledge were not modified. No startup service or remote source push
was performed. GitHub About was updated and verified to reflect the new read-only remote scope.

Current blocker: Windows reports the WLAN profile as Public and denied creating the requested
address/port/LocalSubnet-scoped firewall rule with "Access denied". The current shell lacks the
required administrator rights; this was an OS permission failure, not an approval-review rejection.
An exact host-side Enable-Firewall.ps1 is ready for an administrator, with an optional exact peer
IP instead of LocalSubnet. The client configuration/certificate/probe bundle is ready for private
transfer. Campus/guest-network peer isolation remains untested. Acceptance is pending until the
second device reaches the port, loads the certificate/profile, discovers tools in Harness and
matches server_info.instance_id. Host preparation alone does not establish that result.

## OpenCode configuration, client adapter and inbox — 2026-11-30

Initial adapter/configuration/schema regression: **52 passed in 3.45 seconds**. Final OpenCode
configuration/inbox checks: **11 passed in 10.29 seconds**. These overlapping counts are not
additive. The generator was exercised through real MCP subprocesses from unrelated working
directories, including Unicode/spaces, explicit database/agent routing despite conflicting
inherited variables, and both V1/V2 configuration shapes. A confirmed OpenCode worker received
its instruction while another worker's inbox stayed empty; attempted unapproved execution failed.
Both author/reviewer routing cases extend the existing bounded scheduler regression.

`npm test`: **5 passed**. `npm run test:package`: **1 passed**, including offline installation,
packaged configuration generation without creating state, and starting that generated command
from outside the installed package. The package contains the adapter, guide and managed example,
and excludes local databases, configuration, backups and knowledge contents.

Installed OpenCode **v2.3.2** passed help/version-only adapter preflight. An isolated real OpenCode
private server connected to the generated `team-knowledge` stdio entry. The initial sandboxed
attempt could not connect to the private server's loopback endpoint; the unrestricted isolated
check succeeded. A cold `mcp list` can show an empty list before workspace boot; loading the
workspace and listing again against the same private server produced `team-knowledge connected`.
This is connection evidence, not a model-driven tool or proposal/feedback cycle.

The ignored local fixture retains one pending `opencode` run instruction and an independent
team inbox instruction awaiting approval. The run is stopped, unattended consent was revoked,
and the temporary server was closed. Existing host configuration, credentials, databases and
historical sessions were preserved. Real model calls, publication and remote pushes: **zero**.
V1 configuration shape is tested through direct stdio; an actual V1 host was not installed/tested.

Full sandboxed Python regression: **161 passed, 2 failed, 3 skipped in 1299.21 seconds**.
Both failures were existing local-Git remote publication/recovery cases: Git's MSYS shell was
denied its `NtCreateDirectoryObject` operation by the sandbox. Each failed test was rerun in a
fresh temporary local repository outside the sandbox and passed (**1/1 in 14.17 seconds** and
**1/1 in 17.88 seconds**), without code changes or any push to a real remote. Thus every
non-skipped case passed either in the complete run or its isolated retry; a second complete
unrestricted suite was not run. The three skips are two PostgreSQL checks without an isolated
DSN and the native Tk widget check without a local GUI display. The existing GUI behavior was
not visually reverified in this task. `git diff --check` passed.

## Optional unattended scheduling and settings GUI — 2026-11-29

Full Python regression: **131 passed, 2 skipped in 599.42 seconds**. The two skips remain the
PostgreSQL checks without an isolated DSN. After final settings-revision and terminal-state
refinements, the combined managed-team regression passed **28/28 in 162.75 seconds**. The final
unattended delivery suite, including the added space-ACL revocation check, passed **8/8 in
69.29 seconds**. Counts across these overlapping runs are not additive.

`python -m pytest tests/test_unattended.py -q` covers default-off/operator-only configuration,
exact bounded author/reviewer execution, current-phase MCP permission, no authority from the
toggle alone, running revocation and no Off/On replay, malformed policy/scope, duplicate work,
worker environment binding, actual stdio permission/revocation, and loss of space write access.
The native Tk test actually creates widgets and invokes Save: it verifies persistence, ordinary
progress changes, stale policy conflict and unavailable-project behavior. Tk/display were
available here; the GUI test skips explicitly when a graphical runtime is unavailable elsewhere.

`npm run test:package` passed **1/1**, checking the new modules, managed configuration example,
packaged guide and `configure` CLI entry in an independently installed offline archive.
`git diff --check` passed. Real provider-model calls, desktop notification integration, cloud
deployment and startup-service installation: zero. The scheduler's simulated provider cycle and
actual MCP subprocess checks are distinct from a real multi-client model-driven run.

The implementation preserves same-account local trust, serial author/reviewer execution,
advisory/publication separation and uncertain-call handling. All real backend/client settings
and historical databases were preserved. Every worker must update/reload the new backend before
the new policy can be relied on; daily toggles then need no MCP restart. See
[unattended configuration](unattended-settings.md).

## Managed onboarding, authorization and duplicate prevention — 2026-11-29

Full Python regression: **121 passed, 2 skipped in 518.61 seconds**. The skips are the existing
PostgreSQL checks without an isolated DSN. After final project-discovery and readable-record
refinements, the final targeted contract suite passed **7/7 in 22.46 seconds**, covering actual
stdio onboarding/approval/execution/completion/inbox delivery, CLI review, operator-tool exclusion,
the built-in host authorization gate, schemas, durable idempotent completion, and transitive
evidence warnings in generated Markdown. Earlier final focused coverage passed 31 with two skips;
overlapping run counts are not additive.

The regression covers confirmed roles and structured boundaries, exact external instruction
matching, rejection, another owner's approval denial, immutable decisions, concurrent preflights,
intentional overlap justification, stale knowledge/evidence, fencing and expiry, human recovery,
atomic result/broadcast failure, restart retrieval, private-document exclusion and Markdown retry.
Legacy scheduler tests verify stopped-run conversion, active-lock rejection and managed execution
denial. Legacy reads remain available; legacy MCP writes without onboarding now fail intentionally.

Reproduce the full regression with `python -m pytest -q` after installing the test extra. The
final targeted check is:

```powershell
python -m pytest tests/test_team_transports.py tests/test_client_schema.py tests/test_team.py::test_completion_and_broadcast_are_one_durable_idempotent_event tests/test_team.py::test_record_preserves_transitive_evidence_warnings -q
```

The existing npm launcher suite passed **5/5**. `npm run test:package` passed **1/1**, verifying the
offline archive includes the team module/guide, installs in an independent directory and starts
a real MCP subprocess. `git diff --check` passed. Local test/runtime artifacts remain ignored.

The user reported that the earlier three-agent local test passed; this implementation did not
repeat provider-model runs. Tests use synthetic users, tasks, artifacts and injected model
transport, alongside actual local MCP/CLI processes. No real client configuration, credential,
historical database or original target-project source was modified. No network service, cloud
deployment, desktop notification, automatic idle-chat wake-up or independent-account security
test is claimed. See [onboarding and migration](team-onboarding.md) before upgrading live workers.

## Successful DeepSeek retry — 2026-11-27

After the user configured credentials locally, one fresh isolated DeepSeek headless marker call
passed: CLI 0.2.2-rc.5, structured final marker verified, exit 0, no timeout. This supersedes the
DeepSeek missing-credential result below. The launching process did not directly observe
DEEPSEEK_API_KEY in process/user/machine environment scopes; the actual successful client call
is the evidence of usable credentials. Credential source was not independently established.
No key was printed, copied into configuration or changed by this test. The existing provider
route and headless profile were retained. Claude Code was explicitly excluded. MCP access and
a real proposal/feedback mailbox cycle remain unverified. The new ignored probe report is under
`.local/deepseek-retry-20261127-80a91bda/results/`.

## Four-client mailbox follow-up — 2026-11-27

Current code adds a shared DeepSeek/Antigravity/Codex/Claude adapter registry, configurable
author/reviewer routing, private MCP run discovery and provider session/token handling. These
client availability observations supersede the earlier CLI-missing observations below.

Grouped Python regression runs cover all 104 currently collected tests: **102 passed, two
PostgreSQL checks skipped**. The main adapter/scheduler/coordinator/feedback/schema group passed
67 tests in 448.55 seconds; workflow/storage/transport/local-fixture boundaries passed 32 with
two skips in 217.75 seconds. Added adapter/probe checks and the legacy environment-mapping check
passed separately. Overlapping focused reruns are not additional unique tests: the latest
adapter suite passed 20 in 0.48 seconds, real stdio plus adapter checks passed 20 in 27.97 seconds,
and the legacy environment check passed in 14.80 seconds. npm launcher checks passed 5/5; the
updated offline archive test passed 1/1 and includes the adapter and Codex/Claude configuration.

Simulated providers exercise Codex/Claude in both directions, DeepSeek/Codex and
Codex/Antigravity through request-changes then acceptance, with exact routing, same candidate/
feedback checks, no publication effects and normalized token counts. Real stdio MCP discovers
19 tools, calls private run discovery, lists/reads the new role mailboxes and retries an original
instruction idempotently. Unknown roles, foreign private runs and absent space access are denied.
The existing lease/fencing, process recovery, task privacy and accepted-search tests still pass.

The isolated ignored `four-client-invocation-20261127` session used a new empty source repository.
`scripts/check_clients.py` made at most one 45-second no-tool marker attempt per compatible client:

| Client | Installed CLI | Marker result | MCP/mailbox model workflow |
| --- | --- | --- | --- |
| Codex | 0.171.0-alpha.13.2 | Verified assistant marker, exit 0 | Not tested |
| Antigravity | 1.5.18 | Verified final marker, exit 0 | Not tested |
| DeepSeek Harness | 0.2.2-rc.5 | Headless started; exit 1, MISSING_CREDENTIAL for deepseek-official | Blocked |
| Claude Code | No executable found | Not invoked | Unverified |

There were three client invocation attempts and two successful model responses. DeepSeek's error
states that the selected headless route needs credentials; no API key was printed or requested
in chat, and no model/provider/login configuration was changed. The sandboxed launcher initially
resolved LOCALAPPDATA into the sandbox package; checking the explicit shipped executable/script
entry with process-only Electron mode verified real headless help. Existing IDE/Desktop settings
were preserved. A successful marker does not certify MCP permissions or an actual feedback loop.

No real proposal/feedback model cycle, cross-machine transport or independent-account isolation
is claimed. Cross-machine worker registration/authentication and portable artifacts remain future
requirements. No original project or historical session was modified, no shared knowledge was
published, and the local knowledge vault is not pushed to the plugin repository.

## SQLite mailboxes and resident scheduler — 2026-11-27

The implementation extends the existing structured feedback/coordinator; see
[deployment and recovery](mailboxes.md) and `tests/test_scheduler.py`. Controlled providers cover
role routing/rejection, idempotent and conflicting messages, exact candidate/feedback bindings,
private task access, exclusive claims, renewals/expiry/stale fences, bounded known-safe retries,
request-changes then accept, blocked/round/no-progress limits, missing artifacts despite exit 0,
response loss, crash-before-atomic-handoff, live child and PID-reuse checks, cancellation, dry-run,
persisted deadlines and resident timeout parking with explicit resume. Acceptance leaves formal
review/publication pending. Legacy file runs and new scheduler runs share the singleton guard.

Actual local Python children test creation-time identity, pipe consumption with 100,000 stderr
characters, heartbeat renewal and timeout cleanup. Actual stdio MCP discovers and calls the three
new mailbox tools while the scheduler lock is held. A separate fresh no-model session discovers
18 tools, exercises send/list/get, and a resident process excludes a second process, permits an
MCP task write and stops with exit 0. These are process/transport checks, not provider-model runs.

Schema compatibility was also checked against a read-only SQLite backup of the historical team
database into the fresh session: initialization preserved all 44 records and 64 events byte for
byte (row-content hashes), with database schema version 1. The original state was never opened
for writing. New aggregate schemas reject unknown versions; no DDL migration was required.

The isolated `.local/mailbox-smoke-20261127` reports remain ignored. `scripts/check_mailboxes.py`
reproduces the no-model deployment check with a new destination. It never calls a provider or
certifies provider permissions. Standalone `dsh`/`agy` lookup and preflight were unavailable; the
installed DeepSeek Desktop helper returned no compatible headless help. Login, model entitlement,
CLI MCP configuration and actual double-client execution remain unverified. Real provider calls
and completed real rounds: **zero**. The fresh configuration caps a later authorized smoke at two
rounds. Historical sessions, original source/results and desktop settings were preserved; no
long solver, shared knowledge publication, remote push, package publication, service deployment,
startup installation or Codex long-term memory update occurred.

The first restricted full run reported 70 passed, two PostgreSQL skips and two existing local Git
remote failures. MSYS could not create its required system object in the sandbox (0xC0000022).
The final scheduler-specific run passed 21 tests, and the later legacy singleton/normal-cycle
guard check passed two tests. npm launcher tests passed 5/5 and the offline package installation
test passed 1/1, including new modules and mailbox documentation. The resident-control test's
initial synthetic polling hook was corrected to yield real time before its passing rerun.

Final unrestricted full suite: **76 passed, two PostgreSQL skips in 587.96 seconds**. Both local
Git remote cases passed. After adding the legacy shared-lock guard, its exclusion check and the
normal legacy request-changes/accept loop also passed (2 tests in 24.28 seconds). The latest
scheduler-specific suite passed 21 tests in 250.22 seconds before that one additional guard test.

## Structured feedback and CLI revisions — 2026-11-27

The feedback/coordinator tests use controlled synthetic clients and disposable SQLite/Git state.
They are not provider-model evaluations. Coverage includes proposal/space permissions, exact
candidate/digest binding, immutable correction history, idempotency conflicts, stale evidence,
author retrieval through actual stdio MCP, operator tool denial, request-changes then acceptance,
round limits, unchanged candidate trees, blocked feedback, timeout, response loss on both author
and reviewer steps, restart reconciliation, zero-exit/no-artifact results, stop/deadline handling,
credential/argv validation and real subprocess-tree timeout cleanup. Acceptance leaves every
proposal pending and creates no publication attempt or grant.

The initial restricted full run reported 50 passed, two PostgreSQL skips and two failures in
existing synthetic local Git remote tests caused by Windows MSYS sandbox permissions. A
targeted unrestricted rerun passed all 22 selected tests, including those two remote cases and
the feedback/coordinator suite. The final unrestricted full suite passed **55 tests**, with
**two PostgreSQL tests skipped**, in 187.48 seconds. A subsequent focused deadline check passed
in 1.94 seconds after adding a guard against starting a client when request preparation itself
exhausts the total deadline. Its runner assertion verifies that no process is launched.
The npm launcher passed five checks and offline package installation passed one check, including
the updated package documentation allowlist. No package was published.

An actual **no-model** subprocess smoke in the new ignored `revision-smoke-20261127` session
discovered 15 MCP tools, appended and retrieved explicitly transport-only `blocked` feedback,
and denied `review`. The seed proposal remained `pending/pending`; accepted knowledge was not
published. `stdio-feedback-smoke.json` records the protocol transcript, exit code and tool list.

The authorized real double-client smoke is **blocked before model execution**. Neither `dsh`
nor `agy` was found through sandbox or real-user command discovery. Read-only package inspection
found Harness Desktop 0.2.2-rc.5 and Antigravity Desktop 2.35.2, which are not evidence of standalone
CLI availability. Therefore installed CLI `--help`, CLI authentication, selected model entitlement,
headless MCP loading and real author/reviewer model behavior remain unverified. Current official
headless/CLI documentation was inspected; no undocumented desktop entry point, UI automation,
credential copying or permission bypass was attempted. Provider-model calls: **0**; completed
real rounds: **0**, configured maximum: **2**.

The isolated session keeps `loop.json`, `run/run.json` (`blocked_preflight`), `run/preflight.json`
and `validation.json` for inspection. CLI `resume` rechecks preflight; because the total deadline
is durable, a substantially delayed installation/login requires a fresh run directory. All original
opt-population-team records and source/results were preserved. Read-only database inspection
confirmed the latest historical proposal was `1dc3b6dd-3f83-4823-8d1b-0a0cb548f1f7`, still pending,
with its external request-changes recommendation; it was not imported as current feedback.

These results do not establish separate authenticated identities, cross-machine operation,
PostgreSQL compatibility, a monetary cost cap, or enforced isolation against same-account code.
See [configuration and recovery](revision-loop.md).

## Local team fixture — 2026-11-27

The clean opt-population-reconstruct source at `c4e7648039190825f0a8a2db2c8ed1c0b35d4747` was captured into a separate local text snapshot. Four source-backed seed documents were reviewed under the user's local test setup authorization and published only to the dedicated local knowledge repository. Four focused unittest checks passed for MCP evidence schema types, revision pinning, accepted/draft isolation, configuration state pinning, prompt rendering and refusal to overwrite a session.

Three actual concurrent stdio MCP subprocesses initialized, listed 13 tools, loaded offers, retrieved identical accepted document hashes and manifest digests, and wrote separate connectivity tasks to the same state file. The installed DeepSeek Harness MCP SDK also negotiated automatically and successfully listed tools and retrieved all four documents. This is SDK-level compatibility evidence, not a claim that a live Harness chat or an Antigravity model session has used the tools.

The captured project ran seven unittests: five passed and two optional SciPy tests were skipped because SciPy is unavailable. Independent saved-CSV validation passed with N=500, 729 constraints, zero violations, D=191 and H=4.717455424726461. No full solver experiments were rerun. Antigravity and DeepSeek desktop MCP definitions were installed with backups; client refresh, actual model runs, identity isolation and end-to-end review of agent-produced findings remain untested. Local session artifacts, configuration backups and smoke transcripts are ignored and contain no claimed full provider trace.

## npm entry point — 2026-11-26

The npm launcher was checked on Windows with Node.js 26.13.1, npm 12.2.3 and an explicitly selected Python 3.12 runtime. `npm test` passed five checks covering runtime discovery, paths with spaces, literal argument forwarding, missing-runtime diagnostics, and real CLI/MCP subprocesses outside the source directory. `npm run test:package` passed an additional archive check: package contents matched the source/documentation allowlist, offline installation exposed the `ak` executable, and the installed MCP initialized and listed tools without exposing publication grants. Relative state was created in the caller directory, outside the installed package.

The default Windows Python aliases could not start in this environment; validation used `AK_PYTHON`. The bundled interpreter has no pytest, so the Python application suite was not rerun for this packaging-only change. The older suite results below remain dated observations. npm checks do not establish Linux/macOS compatibility, npm registry publication, remote MCP service support, or distributed synchronization. `package.json` is private; team distribution uses a local `npm pack` archive and requires preinstalled Python and Git.

## Implemented and exercised

The application runs on Windows with Python 3.12.7 and Git 2.45.1. The final isolated integration suite reports **29 passed, 2 skipped in 123.12 seconds**; the two skips are PostgreSQL checks because no isolated PostgreSQL DSN is available. Test data and all Git remotes are synthetic local repositories. Windows sandbox restrictions on Git's MSYS transport required running the synthetic full suite outside the restricted process sandbox. Git commands explicitly enable long paths; the test repositories stay in ignored `.local/`. A real stdio MCP subprocess completed initialization and listed 13 tools without exposing review. The 0.1.0 wheel built successfully and its isolated import/CLI smoke check passed.

Covered scenarios include:

- Exact accepted-commit reads while the knowledge branch advances; pending candidates cannot be searched as accepted knowledge.
- Missing, corrupted, wrong-branch and invalidated required context; corrupt Git objects; wrong session, manifest, receipt and old epoch rejection.
- Host request manifest and exact payload digest; response loss never generates a successful receipt.
- Space authorization before retrieval, inaccessible private documents, denied review/acknowledgement transports and cross-space evidence refusal.
- Compare-and-swap contention, expiring task leases, stale fencing tokens and immutable proposal idempotency keys.
- Approval separate from publication authorization; rejected, scope-narrowing and additional-evidence decisions stay pending; changed evidence/policy invalidates approval.
- Rename, stable IDs, deletion, explicit replacement and transitive evidence/dependency invalidation.
- Local publication interruption after Git succeeds but before the database receipt; recovery with the same attempt ID after service restart.
- Actual Git push to disposable local bare remotes, concurrent remote advance refusal, a rejecting receive hook, and lost push response reconciliation before retry.
- Consistent SQLite backup, Git bundle restore including pending candidate refs, checksum corruption rejection and index rebuild on restored snapshots.
- CLI subprocess invocation and MCP initialization/tool calls; review and grant tools are absent from the agent transport.

## Actual host validation

The instrumented Ollama adapter was tested against an installed `gemma4:e2b` model through the real loopback HTTP chat endpoint. It sent an 835-byte synthetic knowledge document pinned to a Git commit; the model returned the expected marker `AMBER-42`. The database contains a response-received host run, exact request digest and model-input manifest receipt. No private files or conversations were supplied. System HTTP proxy inheritance initially caused connection loss/timeouts; bypassing outbound proxy configuration for the loopback adapter resolved this. Earlier failed runs remain `delivery_unknown` and have no success receipt.

The live report is produced locally by `scripts/demo.py`; `.local/` is intentionally excluded from Git. Successful generation does not prove understanding, agreement, retention, server-side non-truncation or any other host's automatic behavior. This integration covers only the built-in Ollama request operation. MCP is guidance mode; no native Codex task gate, Obsidian plugin or general editor interception was tested.

The adapter follows Ollama's [chat API](https://docs.ollama.com/api/chat). The stdio server implements the pinned [MCP 2025-06-18 tool protocol](https://github.com/modelcontextprotocol/modelcontextprotocol/blob/main/docs/specification/2025-06-18/server/tools.mdx); it has application transport tests, not official cross-host certification or a claim of supporting every later protocol revision.

## Retrieval baseline

`scripts/evaluate.py` runs three synthetic questions nine times, checking exact IDs, misses, unexpected/stale results, committed context bytes and query latency including authorization/index rebuild. The final single-document run had zero misses/unexpected/stale results, 835 bytes for each positive result, median 469 ms and maximum 506 ms on this machine. These are a smoke baseline and cannot justify conclusions about realistic semantic recall, Chinese tokenization, large repositories or GraphRAG. Repeat runs produce local JSON reports; numbers are snapshot-specific.

## Unverified and remaining work

- PostgreSQL code and optional contract/workflow checks exist, but there is no actual PostgreSQL result. Locking, migrations, backup and distributed use are not inferred from SQLite tests. Provision an isolated PostgreSQL instance next and run the optional tests before claiming compatibility.
- No authenticated multi-user network service or independently authenticated human reviewer exists. OS account/filesystem trust is the supported boundary. Same-account malicious code can bypass cooperative transport restrictions.
- Existing nonempty knowledge repositories require reviewed import; automatic editor change ingestion and cross-project sharing proposals are not implemented.
- The application's knowledge publication workflow was tested only with local bare remotes. No real hosting provider, remote authentication, branch protection, network outage transport or external deployment was exercised for that workflow. Application source-code delivery to GitHub is a separate operator-authorized Git operation.
- The in-memory lexical index rebuilds per query. No semantic index, automatic graph extraction, community summaries or large-scale evaluation exists.
- Backup/restore is local SQLite plus Git bundles; no offsite retention or PostgreSQL disaster recovery drill was performed.
- No formal model or model checking was used. Tests do not prove natural-language claims true.

## Delivery status

Implementation and documentation are organized into separate Conventional Commits for the core service, backup/recovery, clients, tests, examples/evaluation and documentation. The application origin is [agent-knowledge-management](https://github.com/ZS912719/agent-knowledge-management.git); source-code pushes are explicitly authorized by the operator and verified against the remote ref. Synthetic knowledge was reviewed under an explicitly automated demonstration policy and published only into its isolated local knowledge repositories; it is not real team knowledge approved by a human. Actual shared knowledge review, external knowledge publication and deployment remain pending separate authorization.
# GitHub-first implementation — 2026-11-30

Source branch: `codex/github-first`; implementation commits `1e90ed7`, `9341c25`, `16f6b8e`,
`d6fe56e`, and Windows standalone UTF-8 fix `0d80d76`. Issues #1–#4 are assigned to ZS912719.

## Checks performed

- Full Python regression: `python -m pytest -q` — **213 passed, 2 skipped**, 658.61 seconds.
  The two skips require PostgreSQL. This run began before the last hardening/UTF-8 edits;
  final changed paths were verified separately below. A second full run was not performed.
- Final focused regression: `python -m pytest -q tests/test_github_tasks.py tests/test_github_ci.py
  tests/test_overlap.py tests/test_transports.py tests/test_team_transports.py` — **39 passed,
  2 PostgreSQL skips**, 39.21 seconds. Counts overlap the full suite and are not additive.
- `npm test` — **5 passed**; `npm run test:package` — **1 passed**, including offline installation,
  the legacy MCP and lightweight GitHub tool discovery without database initialization.
- Team task Issue Form parsed using PyYAML; required keys and unique field IDs passed.
  Workflow structure, immutable Action SHAs, trusted tool execution and separate publication
  permissions are checked in `tests/test_github_ci.py`. Hosted execution is not inferred.
- Installed OpenCode **v2.3.2** returned help/version and supports `run`, `--standalone`,
  `--model`, `--agent`, and JSON output. No provider or model invocation occurred.
- Actual authenticated read-only stdio MCP against this private GitHub repository: **4 tools**,
  **4 assigned Issues**, Issue retrieval and committed context retrieval passed; write tool calls
  were denied. Shared-context revision was `d6fe56e`. The test exposed Windows legacy stream
  encoding; enforcing UTF-8 fixed it and a non-UTF-8 subprocess regression now covers that case.
- Repository About description updated and read back; `git diff --check` passed.
- After pushing the feature branch, the writable progress adapter updated execution assignment
  and published one own-author `in_review` summary for each of Issues #1–#4. Repeating every
  identical progress call returned `changed: false` without an extra comment. This is a real
  same-account GitHub write/idempotency check, not a distributed claim or multi-account test.

Tests cover pagination, repository/input validation, explicit write opt-in, own-author summary
updates, duplicate-summary ambiguity, uncertain writes, source snapshot immutability, direct blob
export despite `export-ignore`, environment filtering, bounded model execution, malformed/missing
reports, base/head and subject bindings, evidence lines, stale/retargeted/tampered publications,
bare source fetch credentials, YAML structure, and standalone Unicode output.

## Material limits

Real model calls: **zero**. Deterministic fake provider responses do not establish model quality,
provider authentication, actual tool-policy enforcement by the installed CLI, or feature equivalence.
Hosted Actions and an independent two-device/account acceptance test were not run. To enable CI,
merge the trusted tools/workflow into the default branch and configure `OPENCODE_REVIEW_MODEL`,
`OPENCODE_REVIEW_KEY_ENV`, and secret `OPENCODE_REVIEW_API_KEY` as documented in
[Actions setup](github-actions.md). Local caller credentials are not copied into CI or another device.
Only the selected API key and a clean runtime environment reach the model process; machine-wide
OpenCode configuration is an operator-controlled prerequisite, not an OS sandbox guarantee.
Model reports remain advisory. No distributed claim, automatic failover, code execution from
untrusted PRs, knowledge grant/publication, or automatic merge was introduced.

## Hosted Actions configuration and onboarding — 2026-11-30

Source runtime: abd1f9215687311a653a7dc27ee7a2f9d6fb8809. Local focused regression:
76 passed in 14.89 seconds; offline package test passed and includes the onboarding prompt.
Hosted run https://github.com/ZS912719/agent-knowledge-management/actions/runs/46501297611
completed successfully on ubuntu-24.04 and windows-latest. Each job installed test dependencies,
ran GitHub/CI/overlap/adapter boundaries, and passed npm launcher and offline package checks.
No provider credential or model call was used by this workflow.

Repository API readback confirmed Actions enabled, model deepseek/deepseek-flash, provider key
variable DEEPSEEK_API_KEY, runtime pin abd1f92, trigger labels, read-only default permissions,
and disabled PR approvals. The requested DeepSeek V4.1 Flash display name was normalized to
the actual installed OpenCode catalog ID and the API ID documented by DeepSeek.

User-approved activation PR #5 added only the review workflow to main at 3d6561d. The broader
runtime development line was not merged. The review workflow is registered and active.
The provider Actions secret was still absent at configuration readback; provider authentication,
model-backed review, and independent-device acceptance remain pending. No desktop secret was
read, copied or uploaded. Secret names were inspected; their values were never requested.

## Final model-backed acceptance — 2026-11-30

Two initial task-check runs (46502613566 and 46504118429) returned incomplete results and
successfully published those failures. The second artifact proved valid NDJSON, four assistant
messages, 29 tool calls and 12 consumed steps, but no final JSON report. First-response raw text
was not retained, so its precise cause was not inferred. Parser hardening alone was insufficient.

Runtime a34e0974301ef03764ec3244f10f86280c009035 adds the report-only MCP submission channel,
keeps exact request/evidence validation, forbids arbitrary output paths and conflicting accepted
reports, redacts known credentials, and retains clean-exit/timeout checks. Local focused suite:
87 passed in 23.10 seconds. Real subprocess stdio tests prove final prose cannot invalidate an
already verified tool report. Offline package test passed and includes the sink. Hosted Ubuntu
and Windows checks both passed: https://github.com/ZS912719/agent-knowledge-management/actions/runs/46505732380

Final acceptance run https://github.com/ZS912719/agent-knowledge-management/actions/runs/46506098964
completed analysis and publication successfully using DeepSeek V4.1 Flash. Downloaded artifact
15421056790 identifies source validated_mcp_tool, status possible_overlap, two findings, 14 checked
paths, process exit 0 with no timeout, and duration 54.1267 seconds. Report bindings reference
base/head 3d6561d800bd777a0810633972eb9d68c72c1940. The independent publisher updated the existing
bot summary at https://github.com/ZS912719/agent-knowledge-management/issues/4#issuecomment-7290477675

The provider Secret is present and was supplied privately by the user. No value was read back,
printed, copied from desktop credentials, or committed. OPENCODE_TOOLS_REF now pins a34e097.
This was manual task dispatch, not an automatic-label, PR-mode, or independent-device acceptance.
Model findings remain advisory and do not establish feature equivalence or authorize merging.

## Direct DeepSeek API overlap review — 2026-12-02

Issue #7 replaces `@opencode/cli` and Node.js in feature-overlap review (`agent_knowledge/overlap.py`,
`agent_knowledge/github_ci.py`, `.github/workflows/feature-overlap.yml`) with direct Python
standard-library HTTPS calls to `https://api.deepseek.com/chat/completions`, without backward
compatibility for `OPENCODE_REVIEW_*` settings. The optional local host-managed mailbox OpenCode
adapter (`agent_knowledge/opencode.py`, `adapters.py`, `docs/opencode.md`) remains preserved.

- Focused Python regression (`python -m pytest -q tests/test_overlap.py tests/test_overlap_report.py tests/test_github_ci.py tests/test_github_tasks.py tests/test_adapters.py tests/test_opencode.py`): **100 passed in 110.27s**, using fake HTTPS transports to verify multi-turn tool calls (`list_files`, `read_file`, `grep_files`, `submit_report`), `reasoning_content` preservation across turns, snapshot path-escape refusal, credential redaction, `incomplete` failure modes (HTTP error, timeout, malformed JSON, step budget, missing API key, slash model ID, non-HTTPS `api_base`), standalone `overlap_report` stdio MCP sink, and updated workflow YAML boundaries without `opencode` or `setup-node`.
- `npm test`: **5 passed**; `npm run test:package`: **1 passed**, including offline installation, packaged `docs/prompts/github-onboarding.md`, preserved local-mailbox `opencode-config`, and GitHub read-tool discovery.
- Unverified in this task: live `https://api.deepseek.com` network call, live Actions run with Secret `DEEPSEEK_API_KEY`, and independent two-device end-to-end acceptance.
