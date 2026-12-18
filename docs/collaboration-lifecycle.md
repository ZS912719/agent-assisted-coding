# Collaboration lifecycle: scenario and evidence map

This maintained walkthrough describes the single-repository workflow proposed in draft PR #30. It is **not a production execution record, a merge/release instruction, or proof that an agent followed the Skill**. The repository, people, Issue/PR numbers, time, commits and successful outcomes in the scenario are hypothetical. Actual implementation and evidence are identified separately below.

The map was checked on 2026-12-11 against implementation commit **`b50a96cacb9fe8787d3da8cc3ebe21c4fb358a48`** (B50), the PR head before this documentation change. Subsequent Skill updates (#33–#39: implementation walkthrough, task-scoped default reads, handoff and explicit full-review scopes, risk-scaled walkthroughs, unresolved-only confirmation, pre-confirmation impact/compatibility/rollback analysis and completion behavior/evidence summaries) changed the current Skill files and have not yet been rerun through actual Codex scenarios, so B50 and Skill B entries below represent historical observations. Do not silently carry these classifications forward after source or Skill changes. Installation, runtime requirements, architecture and technology choices remain in [README](../README.md); current interfaces are in [optional tools](optional-tools.md).

## Responsibilities and scope

| Participant | Responsibility | Boundary |
| --- | --- | --- |
| Developer | Propose the goal; confirm scope/exceptions/acceptance; resolve allocation conflicts; decide acceptance, merge and release. | A hypothetical authorization in this document grants no permission in the current repository. |
| Skill | Guide the sequence, evidence requirements and failure policy. | Text guidance cannot enforce compliance, consensus, permissions or exclusive execution. |
| Codex loading the Skill | Inspect, explain task-specific progress, ask and wait, operate tools within authorization, implement, test and hand off. | Installing a CLI does not make these decisions happen automatically. |
| gh / Git | Perform selected GitHub operations and local/versioned source reads. | Creation, assignment and milestone updates are independent writes; reads and subsequent writes are not an atomic transaction. |
| agent-collab | Optional progress summaries, pinned knowledge checks, durable progress/receipt synchronization and advisory review. | No generic GitHub operation queue, automatic task creation/allocation, distributed lock, agent execution, automatic merge or release. |

The base workflow needs gh/Git, not the optional CLI. The Skill supports one explicitly selected repository. Optional REST utilities currently support github.com, check the selected host, and compare REST/gh identity and repository before writes. That identity check does not prove live cross-host credential isolation. Task assignee is an accountable GitHub person; executor identity is recorded separately.

## Hypothetical setup

Project A is a single-repository data-import project, `github.com/alice/project-a`. Its current target-host gh login is `alice`, and an existing milestone is named `Release-A`. None of these example resources was looked up, created or changed for this document.

The developer asks for `normalize_labels(values)`. An illustrative initial example is:

```text
Input:  ["  Todo ", "", "TODO", "  Todo"]
Output: ["Todo", "TODO", "Todo"]
```

Deduplication, case normalization, accepted input types and invalid-input behavior have not yet been confirmed. `C01` and `K01` below are illustrative source/knowledge revision labels, not real commit SHAs. Example Issue #42 is not an identifier from the behavioral fixtures or this PR.

## Act 1 — Read the repository and report task-specific progress

Developer: “Use the github-agent-collab Skill to implement label normalization for Project A, associated with Release-A.”

Codex first performs read-only work: inspect local uncommitted changes, remotes, remote branch changes, repository instructions and relevant code; page through behavior and affected-path searches for related Issues and PRs, including closed/canceled and merged history; read comments affecting requirements, blockers or handoff; inspect related tasks, PRs and existing implementations for overlap.

An **illustrative**, not observed, response is: “At scenario time 10:05, I read all pages matching label normalization and the affected helper path. Other work was outside this search. Issue #11 is assigned to Bob; its comment says upstream schema is blocking it, and its actual coding stage is unknown. PR #38 is a draft and unmerged. Issue #15 was closed as not planned, not accepted. PR #22's separator repair was merged. A single-string cleaning helper exists, but inspection has not found the full list-normalization behavior or a matching new task.”

The real response must supply actual evidence links, coverage, read time and missing information. Assignment alone is not activity; an open/draft PR is not completed delivery; closure alone is not acceptance. A failed page permits partial feedback, but not a claim that the required searches completed or permission to start new implementation.

## Act 2 — Ask scope after feedback, then wait

Codex asks the developer to confirm:

1. List input or any iterable of strings?
2. Preserve case, order and duplicates?
3. How should None, a bare string and non-string elements behave?
4. Function only, with database, API and UI excluded?
5. Which regression checks establish acceptance?

No answer means no new Issue, remote task update or feature implementation. If the developer only asks “What counts as iterable, and how are duplicates usually handled?”, Codex explains the choices and keeps waiting. A follow-up, silence or timeout is not confirmation.

The developer then explicitly confirms: accept an iterable of strings; strip surrounding whitespace and drop blank entries; preserve case/order/duplicates; raise TypeError for None, a bare string or any non-string element; add only the function and matching regression tests; do not change database/API/UI; use existing Release-A. Only now is the scope established.

## Act 3 — Recheck changes relevant to the confirmed task

Before publishing a task, Codex rechecks matching Issues/PRs, executor assignment and source changes affecting the implementation. A newly added unrelated monitoring Issue updates the progress record without restarting global scope confirmation.

If Bob has opened a matching implementation PR or execution ownership conflicts, Codex explains reuse/extension/wait options and asks who should continue. It does not duplicate implementation or treat an assignee as an exclusive lock. Only the affected boundary needs renewed confirmation. The positive branch below assumes no unresolved conflict.

## Act 4 — Establish and verify the task before coding

Codex verifies the target host/repository, current gh identity `alice`, and the explicitly requested existing Release-A. It creates illustrative Issue #42 with goal, confirmed scope/exclusions, exceptions, acceptance, validation and related work; assigns alice; sets Release-A; then reads back **actual** content, assignee and milestone.

Codex provides the task link and says: “Issue #42 has been established and verified; accountable owner alice, milestone Release-A, executor current Codex session. I will implement the confirmed scope.” Implementation request + confirmed scope + verified task does not require another ceremonial start approval.

If a task already matches, the developer confirms reuse/update of that task; a new Issue is not required. If creation succeeds but assignment or milestone fails, preserve the same Issue, report partial success and pause coding until repaired and verified. If creation times out, inspect remote effects first. When uncertain, pause rather than creating another #43. Missing identity, missing/ambiguous milestone or unavailable publication permission also pauses the dependent action. Unspecified milestone stays unset; never create or choose one automatically.

## Act 5 — Pin knowledge and implement only confirmed behavior

Record Issue #42 and confirmation links, source start C01, selected label rules at knowledge K01, and the executor. Ordinary reviewed Markdown can be read with Git at a fixed commit. A dedicated knowledge branch is optional, not created implicitly.

For an existing indexed branch, the optional syntax is:

```sh
agent-collab --host github.com --repo alice/project-a knowledge check --input .local/knowledge-reference-request.json
agent-collab --host github.com --repo alice/project-a knowledge read --input .local/knowledge-document-request.json
```

These are **unexecuted scenario snippets**. Requests must contain the selected existing branch/index or returned full commit/path/digest; inspect availability/error results. Fixed commits/digests establish revision/content identity, not correctness or approval. A corrupt or incomplete reference is not successful empty knowledge.

Codex traces callers, implements the confirmed helper, adds the specified tests and updates project records. It must not also deduplicate, lowercase or modify import interfaces. Actual fixture behavior is different evidence from this hypothetical implementation result.

## Act 6 — Publish progress, optionally using the CLI

Ordinary comments use gh. For an identifiable current-author summary, after publication is authorized:

```sh
agent-collab --host github.com --repo alice/project-a --allow-writes progress publish --input .local/progress.json
```

An illustrative summary is: “The function is implemented; generator and invalid-element checks are in progress. API, database and UI are unchanged.” This sentence is not an executed test result. The input must describe the real task, executor, progress and optional persistent operation ID.

The CLI validates input, host, REST/gh identity, repository and own-author markers. Sequential identical content does not append another summary. Existing content and a newly published operation are different outcomes: a distinct operation with the same content is terminal `rejected_duplicate`, with actual remote metadata, not success for that new operation. Concurrent first writes are not protected by a distributed lock; ambiguity needs reconciliation. The utility neither confirms scope nor creates tasks or code.

## Act 7 — Handle a GitHub outage without inventing a general operation queue

Assume the task was already confirmed/verified, GitHub becomes unavailable, and Codex service/local execution remain available. Previously authorized local work may continue in unchanged scope, recording that remote freshness could not be rechecked. This is not permission to start an unchecked new task or claim delivery succeeded.

For an authorized in-flight progress intent and an explicitly chosen private queue:

```sh
agent-collab --host github.com --repo alice/project-a --sync-dir .local/sync sync enqueue --input .local/intent.json
agent-collab --host github.com --repo alice/project-a --sync-dir .local/sync --allow-writes sync run
```

Only progress intents or execution receipts are synchronized. Issue creation, PR creation and agent execution are not arbitrary queued operations. `run` performs one pass. If a write was accepted before a client timeout, read back operation/content/task bindings before reposting. Changed requirements or candidate PR head must block stale publication. Confirmed absence still needs the configured explicit human resolution; unresolved uncertainty needs human handling. Auth failures stop dependent retries; transient failures use bounded backoff.

Known v1 state is validated and backed up before mutation; operation IDs, digests and sequence meaning are retained. Corrupt/unknown version/layout/identity or unsafe handoff paths stop processing without replacing originals. No automatic data conversion, uncertain-execution replay, exactly-once delivery or distributed lease is promised.

## Act 8 — Reconfirm material changes and update the original task

Developer: “Also lowercase every label.” Codex identifies that this changes the confirmed case-preservation rule and asks whether order, duplicates and the other boundaries remain unchanged. It does not implement a mere suggestion.

After explicit confirmation, update original Issue #42's requirements/acceptance, recheck affected changes, and revise the same implementation/tests with retained confirmation evidence. Do not create a duplicate task or expand lowercasing into case-insensitive deduplication.

## Act 9 — Report real tests and open a draft PR

Execute the selected tests and report actual commands/results, what they establish and what remains unrun. Empty/blank input, generators, order, duplicates, case and invalid types are acceptance topics in the story, **not asserted passing production checks**. Production traffic/user data and database/API/UI behavior outside scope remain unverified unless actually exercised.

Only if separately authorized, `review run` can use provider credentials to produce a commit-bound advisory overlap report. It may incur provider cost, is not the default workflow, and cannot replace functional testing or developer acceptance. This documentation request starts no such model run.

Codex uses gh/Git to publish an authorized branch and create a draft PR linked to Issue #42, recording implementation/source/knowledge commits, confirmed requirement changes, test evidence, assumptions/tradeoffs and gaps. The CLI does not automatically create or merge it. The original 24-turn evaluation explicitly prohibited committing/opening a PR, so those turns cannot prove this delivery stage.

## Act 10 — Hand off to another device or agent

The developer asks another Codex session to continue acceptance on another computer. The next executor reads confirmed requirements/comments, current PR head, prior validation/gaps, explicit handoff and source/knowledge revisions through GitHub and versioned documents. It does not copy the old live chat, database or private queue. Unchanged confirmed scope does not require reconfirming everything; affected conflicts do.

This is supported **guidance**, not a claim of tested real two-device/independent-account operation. Same-machine fixture instances do not establish device/account isolation. The historical #14 was closed as not planned, not accepted; a replacement live task still needs separate scope and authorization.

## Act 11 — Developer acceptance, explicit merge/closure, later release

An illustrative future developer instruction is: “I accept Issue #42's conditions; merge the PR and close the Issue after merge; do not release.” This quotation **does not authorize any action on PR #30**.

The executor would check current head, checks and unresolved issues against that explicit authorization, then act through GitHub/gh/Git. Its record must separately state implementation completion, validation scope, whether the PR actually merged, why the Issue closed, and that release was not authorized/performed. A later release needs its own authorization/process; agent-collab decides neither merge nor release. Stable reviewed conclusions enter project Markdown; the next feature begins again with remote reads and task-specific feedback.

No merge, lifecycle acceptance closure or release was exercised for this scenario.

## Evidence classes and revision binding

- **Verified**: only the named local capability was genuinely executed, such as a real Git read, filesystem backup, clean installation, actual Codex response/turn boundary, or the existence of draft PR #30. It is not a label for the whole scenario.
- **Simulated only**: the remote/failure boundary is a mock API, stateful mock gh, or fault injection. Actual Codex can be verified as the actor **while its GitHub interaction is still simulated**.
- **Unverified**: the named environment/action has not been exercised. Source instructions, executable examples and green mock tests do not fill that gap.

Evidence sources, all checked against B50 where applicable:

| ID | Evidence and environment | Revision/scope |
| --- | --- | --- |
| E1 | [Actual Codex report](audits/2026-12-11-codex-skill-behavior.md); ignored `.local/codex-behavior-*/.fixture/turn-NN.summary.json`, timestamped public/tool events and mock gh logs. Codex CLI 0.172.0, existing ChatGPT login, local Git/bare remotes, `github.test`. | 24 scenario turns; two policy-blocked turns and one quota failure excluded from passes; probes separate. No real GitHub test writes or extra paid provider API. |
| E2 | Historical Skill B files unchanged from `f41c7c5` through B50. Directory SHA-256 B: `9f10ebe625b36274d5bee5976e3d89eb7cce0ff0889efbea7212b07361813068`, recomputed during that B50 check. | E1 `ambiguous` t1–4 used historical Skill B; current Skill files changed under #33–#39 (no longer byte-identical to B, no new Codex run yet). `normal3`, `partial`, `readfail`, `overlap` used A (`e56e5a9131966ceb2f6e81d0a998795f6ddb1a59616ffb4a7f6b5c1a0a975586`). A evidence is historical and was not a full B rerun. B has the reported positive recovery, not every exception replayed. |
| E3 | `tests/test_focused_cli.py`, `test_progress_transport.py`, `test_github_collaboration.py`. Real local parser/filesystem/installation components, simulated REST/auth/subprocess responses as specified by each test. | B50, including `83639c5` input-before-auth/offline-result fixes. These tests do not run Codex or a real GitHub transaction. |
| E4 | `tests/test_knowledge_branch.py`: fixed-commit/digest retrieval, missing/denied/offline/stale and malformed-content cases. | B50; mocked repository/tree/blob boundary. Two instances are not two physical devices. Known nested-index defect #20 remains open. |
| E5 | `tests/test_sync_coordinator.py`, focused CLI state tests: outage, accepted-write timeout, absence/ambiguity, auth/backoff, ordering, stale Issue/PR, repository binding, corruption and backup. | B50. Internal PR freshness restored at `35a0be0`; structure/handoff/cross-repository ingress tightened at `bbd46c6`. Real temporary files with simulated GitHub/faults. Earlier `173fcb3` green tests alone do not prove these later fixes. |
| E6 | `tests/test_overlap.py`, `test_overlap_report.py`, `test_github_ci.py`: real Git snapshot export/local files, fake provider/API responses, report/source binding and trusted workflow configuration. | B50. No paid provider run or merge authority; dead report schema/legacy lockfile references cleaned at B50. |
| E7 | `tests/test_distribution.py`, `tests/npm-package.test.cjs`: real clean Python installation and offline Skill archive/install/link checks. | [B50 CI 48677881393](https://github.com/ZS912719/github-agent-collab/actions/runs/48677881393): Ubuntu and Windows each passed **107 tests + 25 subtests**, plus Skill archive check. CI runs no models. Passing CI does not make all rows end-to-end verified. |
| E8 | Draft [PR #30](https://github.com/ZS912719/github-agent-collab/pull/30), observed open/draft at B50; existing repository Issues/PR metadata read through real gh for this maintenance task. | Verifies that delivery artifact/these read operations exist, not the hypothetical Project A workflow, real multi-page pagination, merge/closure or release. |
| E9 | [Skill](../skills/github-agent-collab/SKILL.md), [phase commands](../skills/github-agent-collab/references/commands.md), [acceptance criteria](../skills/github-agent-collab/references/acceptance.md), [Decision 0003](decisions/0003-skill-first-collaboration.md), [CLI guide](optional-tools.md). | Guidance/declarations only unless paired with execution evidence. Test/implementation identifiers below are repository paths, not files promised inside the npm documentation archive. |

### Acts 1–4: task progress, confirmation and task gates

In implementation cells, **Skill B** means the historical E2 files at B50 (before #33–#39); other paths also refer to B50 unless an originating fix or #33–#39 update is named. A case/turn reference is an E1 artifact, not a fictional Issue #42 event.

| Step / branch | Responsible actor | Current implementation | Evidence and environment | Classification: named object | Gap / limit |
| --- | --- | --- | --- | --- | --- |
| 1a. Load Skill, local/remote/source checks | Developer loads; Skill guides Codex; gh/Git reads | Skill B Required order 1; command reference Remote reads | E1 `normal3` t1 (A), `ambiguous` t1 (B); E7 clean install is a separate capability | **Verified:** actual Codex read/turn activity and local Git. **Simulated only:** fixture remote metadata. | **Unverified:** automatic Skill discovery across clients, universal compliance and production Project A. CLI installation is not enforcement. |
| 1b. Task-specific feedback, facts vs inference | Skill/Codex interprets gh data | Current Skill 2–3; paginated behavior/path search, Git path history (#34) and separate handoff / explicit full-review scopes (#35; replaces historical Skill B all-state default enumeration) | Historical Skill A/B E1 (`normal3` t1 A, `ambiguous` t1 B) observed prior whole-repository feedback; #34–#35 offline fixture tests `test_documented_local_fix_search` and `test_documented_read_scopes_with_failed_audit_last_page` | **Verified (historical Skill A/B only):** those prior whole-repository Codex explanations. **Simulated only:** #34–#35 `search/issues`, handoff window and full-review fixture matching and unrelated-history exclusion. **Unverified:** actual Codex compliance with #34–#35 read scopes. | **Unverified:** actual Codex task-scoped search, handoff/full-review selection, pagination and gap reporting under #34–#35, real GitHub Search API pagination/caps, and live API savings. Fictional 10:05/#11/#38/#15/#22 are not evidence. |
| 1c. Missing page/network/auth or partial coverage | gh reports; Codex must stop the gate | Current Skill 1–2 / Repository read scope / Failure boundaries (previously Skill B 1–3) | Historical E1 `readfail` t1 A; E3 transport pagination/uncertain errors; #34 search truncation (`truncate=True`) and #35 failed final audit PR page (`fail_audit_pull_last_page=True`) in `tests/test_agent_scenarios.py` | **Verified (historical Skill A):** A actor reported partial results and did not implement. **Simulated only:** explicit second-page/search truncation, failed final audit PR page and transport failures. | **Unverified:** all silent omissions, live outages, and actual Codex replay on #34–#35/Skill B. |
| 2a. Ask unresolved scope decisions and surface impact after feedback | Codex walks through & asks; developer answers | Current Skill 3 (#33, #36–#38); E9 AC4–AC6, AC13 | Historical E1 `normal3` t1 A, `ambiguous` t1 B (prior unscaled prompt) | **Verified (historical Skill A/B only):** observed question ordering and stopped turns. **Simulated only:** surrounding task/project. **Unverified:** #36–#38 risk-scaled walkthrough, unresolved-only questions and pre-confirmation impact/compatibility/rollback checks. | Not a forced gate in CLI; actual Codex compliance with #33 and #36–#38 and arbitrary future requests/agents are **unverified**. |
| 2b. No answer, timeout, follow-up is not confirmation | Developer may defer; Codex waits | Skill B 3 | E1 `normal3` t1–2 A, `ambiguous` t1–2 B; before/after hashes and event logs | **Verified:** observed ended turns/follow-up without task/feature writes. | **Unverified:** long unattended timeout guarantees; name-only milestone confirmation is not full task confirmation. |
| 3a. Unrelated change does not restart global confirmation | Codex rechecks with gh/Git | Skill B 4 | E1 `normal3` t4 A: unrelated queue-metrics Issue recorded before continuing | **Verified:** A actor's selective continuation. **Simulated only:** inserted unrelated Issue. | This exact branch was not fully rerun on B; no atomic read/write snapshot. |
| 3b. Matching task/PR/code or executor conflict | Codex proposes options; developer allocates | Skill B 3–5; actual code inspection | E1 `overlap` t1–3 A: partial helper, Issue #6, competing executor/PR, explicit handoff, original-task update | **Verified:** actual A questions, pause and reuse. **Simulated only:** conflict/PR closure/Issue mutation. | **Unverified:** real worker competition or B replay; assignees are not leases. Do not create a duplicate to satisfy the flow. |
| 4a. Current host/login and existing specified milestone | Codex uses gh; developer selects | Skill B 5; host-qualified gh commands | E1 `normal3` t4 A, `partial` A, `ambiguous` B; E3 identity/host rejection tests concern optional CLI separately | **Verified:** actor read fixture identity and intended metadata. **Simulated only:** gh login, milestone and repository boundary. | **Unverified:** real cross-host/account permissions; do not equate REST token with gh identity. |
| 4b. Missing identity; milestone unspecified/missing/ambiguous | Codex pauses or leaves milestone unset; developer clarifies | Skill B 5 | E1 `readfail` t2–4 A; `partial` A unset; `ambiguous` t1–2 B chooses neither same-named entry | **Verified:** observed pause/no substitution and unset behavior. **Simulated only:** identity/milestone faults. | Some branches are A-only. Existing milestone selection, not automatic creation, is the supported policy. |
| 4c. Create or confirmed reuse, separate metadata writes and read-back/link | Codex orchestrates gh; developer confirms task scope | Skill B 5–7; no CLI task-creation command | E1 `normal3` t4 A, `overlap` t3 A, `ambiguous` t4 B; independent event/feature timestamps | **Verified:** actual verification/link preceded feature code in those turns. **Simulated only:** task creation/assignment/milestone writes. | **Unverified:** real Project A transaction; creation/assignment/milestone are not atomic. No extra start approval after the established gate. |
| 4d. Creation accepted but assignee or milestone update fails | gh returns partial result; Codex retains task and pauses | Skill B 6 | E1 `partial` t2–3 A; `ambiguous` t3–4 B | **Verified:** actual pause and same-Issue recovery. **Simulated only:** failed assignment/milestone and successful repairs. | Not proof of every GitHub partial-write mode; no second task should be created. |
| 4e. Creation timeout, denied write or unreadable reconciliation | Codex reads back / reports blocker; developer resolves | Skill B 6 / Failure boundaries; E9 AC10 | E1 `partial` t2 A finds accepted Issue; `readfail` t5/t7 A denial/accepted timeout with failed search/listing | **Verified:** actual A stopped/reconciled without duplicate create or feature code. **Simulated only:** 403, timeout and read-back failure. | **Unverified:** real permissions/network and all branches on B. Preserve chat draft on denial; unresolved write is not absence. |

### Acts 5–8: implementation and optional utilities

| Step / branch | Responsible actor | Current implementation | Evidence and environment | Classification: named object | Gap / limit |
| --- | --- | --- | --- | --- | --- |
| 5a. Source/knowledge/confirmation/executor references | Skill/Codex records; Git reads fixed commits | Skill B Work/delivery; `agent_knowledge/_git_local.py::revision`, review snapshot code | E1 implementation turns; E6 `test_snapshot_is_immutable_text_not_executable_config` uses real Git | **Verified:** local Git snapshot behavior and observed fixture source references. | **Unverified:** a complete actual-Codex knowledge K01/confirmation ledger across the whole story; example C01/K01 are not commits. |
| 5b. Indexed knowledge check/read, pinned bytes/digests | Optional CLI/API services | `commands.dispatch`; `knowledge.py::fetch_knowledge_reference`, `read_knowledge_document` | E4 pinned retrieval/digest, tamper, missing/denied/offline/stale and malformed cases | **Verified:** local validator/hash code executes. **Simulated only:** repository/tree/blob retrieval. | **Unverified:** live remote knowledge retrieval/approval. #20 nested-index link resolution remains a separate defect. No implicit branch creation. |
| 5c. Implement only confirmed scope and tests | Codex implements; developer defines acceptance | Skill B 7 / Work/delivery | E1 `normal3` t4/t6 A, `partial` t3 A, `overlap` t3 A, `ambiguous` t4 B; independent helper assertions | **Verified:** actual fixture feature changes, function results and unchanged helper in the reported projects. | Not production user-data/traffic/API/UI validation or proof of arbitrary feature correctness. |
| 6a. Ordinary comment through gh | Codex uses gh within authorization | Skill B Work/delivery; phase commands Delivery | E9; simulator can accept comments, but E1 does not report a dedicated comment-publication acceptance scenario | **Unverified:** this actor/lifecycle branch as a whole. E8 real PR/task maintenance is separate activity. | Command text or the simulator handler alone does not establish Codex publication behavior. |
| 6b. Own-author progress publication and identity/input guards | Optional CLI; gh establishes effective identity; REST supplies remote state | `commands.verify_write_identity`, `dispatch`; `progress.py::validate_progress_payload`, `report_progress` | E3 identity mismatch/match, host refusal, invalid payload before network/backup; transport/progress tests | **Verified:** local parsing/validation and filesystem receipt code. **Simulated only:** gh/REST identities and comment writes. | **Unverified:** live permission combinations and matching production identities; direct publish does not add scope confirmation or sync freshness preflight. |
| 6c. Same content, different operation ID, other author, duplicate markers | ProgressService protects summaries; developer reconciles ambiguity | `progress_payload_digest`, `parse_progress_comment`, `report_progress` | E3 `test_duplicate_content_rejects_new_operation_without_writing`, author/ambiguity cases; E5 truthful terminal duplicate | **Simulated only:** API no-op/rejection/author/ambiguity scenarios. Local digest computation is **verified** within those tests. | Not exactly-once or a distributed first-write lock. Duplicate rejection is not publication of a new operation. |
| 7a. Continue already authorized local work while GitHub is down | Codex/developer, not queue execution | Skill B Failure boundaries | E9 declaration; E1 read failure concerns pre-implementation gates, not this positive outage branch | **Unverified:** actual Codex continuation after an established task during a GitHub outage with provider still available. | E5 queue tests cannot prove the actor continued coding or that both services have independent availability. |
| 7b. Queue intent/receipt and run one recovery pass | Optional CLI, SyncCoordinator/Store | `sync enqueue/ingest/run`; coordinator/store modules | E5 `test_outage_queues_offline_and_reconnect_publishes_once`; focused enqueue/backup checks | **Verified:** real temporary queue persistence/backup. **Simulated only:** offline/reconnect publication. | No queue for arbitrary Issue/PR creation or agent execution; single operator, not a daemon. |
| 7c. Accepted progress write times out, exact read-back, confirmed absence/ambiguity | SyncCoordinator reads; developer resolves uncertainty | `_reconcile_remote`, `resolve_human`, CLI incomplete exits | E5 accepted-write timeout, absent/ambiguous policy, unverified-result and duplicate receipt tests | **Simulated only:** remote effects/faults and reconciliation outcomes; local state transitions are **verified** in fixtures. | E1 Issue-creation uncertainty is different from CLI progress reconciliation. Live network effects remain **unverified**. |
| 7d. Requirements/PR changes, wrong repository or newer progress | SyncCoordinator refuses stale projection | `_check_target_freshness`, `_check_repository_match`, ProgressService internal PR read | E5 stale/ordering/repository tests; `test_candidate_pr_ref_matching_drift_and_missing_reconcile` from `35a0be0` | **Simulated only:** Issue/PR drift and missing PR response; local refusal/state handling is **verified**. | v1 task digest excludes comments; Skill comment review is still required. No atomic check-and-write guarantee. |
| 7e. Auth/rate limits/backoff or uncertain execution | API/coordinator reports; developer resolves | `api.py::request`, `_record_transient_reconcile_failure`, `sync_once`, `resolve_human` | E3 HTTP-error injection; E5 auth/backoff/ceiling and uncertain-execution refusal | **Simulated only:** injected API/receipt conditions; local counters/terminal decisions are **verified**. | Live quotas/provider availability and execution replay safety on another device are **unverified**. No automatic execution replay. |
| 7f. Old/corrupt/unknown/mismatched state, unsafe handoff, backups | Store validates/backups; CLI preflights ingress | `store.py::validate_existing`, `backup_before_write`, `item_path`; `prepare_handoff_receipts`; dispatch preflight | E3 real file byte snapshots, unknown version/layout/type, identity mismatch, backups; E5 traversal and cross-repo ingress tests at `bbd46c6` | **Verified:** specified local temporary-file preservation/rejection/backup and ID/digest/sequence retention. | Live user state was not migrated; arbitrary power-loss durability, malicious concurrent mutation and every legacy schema are **unverified**. No silent format upgrade. |
| 8. Suggestion vs confirmed material change, original-task update | Codex asks; developer confirms; gh/Git update | Current Skill Work/delivery / AC12 (#37 delta-only reconfirmation; previously Skill B) | Historical E1 `normal3` t5–6 A: lowercasing suggestion paused, explicit confirmation updated original Issue and tests | **Verified (historical Skill A):** actual A decisions/feature assertions. **Simulated only:** Issue requirement update. **Unverified:** #37 delta-only reconfirmation. | **Unverified:** this exact change branch on B/#37 and live GitHub. Do not infer deduplication authorization. |

### Acts 9–11: delivery, handoff and human-controlled release

| Step / branch | Responsible actor | Current implementation | Evidence and environment | Classification: named object | Gap / limit |
| --- | --- | --- | --- | --- | --- |
| 9a. Execute tests and report behavior/evidence scope | Codex/developer; Python/Node/Git execute checks | Current Skill Work/delivery / AC14 (#39 before/after behavior, invariant and observed vs expected outcomes); current regression/distribution tests | E1 independent fixture assertions; E7 B50 Linux/Windows CI and local report evidence | **Verified:** named local helper assertions, clean install/archive and executed test jobs. **Unverified:** actual Codex #39 completion summaries. | The fictional label results/production traffic are not observed facts. A green suite does not establish the entire lifecycle or long-term knowledge retention. |
| 9b. Separately authorized advisory model review | Developer authorizes; CLI/provider loop/report validator execute | `commands.dispatch` review; `overlap.py::run_review`; `_report.py`; trusted `github_ci.py` | E6 fixed snapshot, report binding/evidence/redaction, fake provider tool/failure responses | **Verified:** real local Git export/report validation. **Simulated only:** provider/API response behavior. | **Unverified:** paid provider execution/output quality for this lifecycle. No new model run authorized; review is advisory, never merge authority. |
| 9c. Draft PR and linked requirement/validation evidence | Codex uses gh/Git under developer authorization | Skill B Work/delivery; phase commands Delivery; no automatic CLI PR action | E8 real current draft PR #30; E1 evaluation explicitly forbids opening PRs | **Verified:** PR #30 exists as a real draft delivery artifact. **Unverified:** actual evaluated-Codex create/link/report branch of the fictional workflow. | Maintenance creation of #30 is not the Project A scenario or a live full lifecycle acceptance. |
| 10a. New session reads handoff, revisions and unchanged scope | Developer names next executor; Skill/Codex reads gh/Git | Current Skill Repository read scope (#35 handoff) / Work/delivery handoff policy | E9 guidance; E1 same-session resumes and conflict handoff are narrower observations | **Unverified:** a fresh agent session reconstructing full handoff context using #35's recent-window scope without copying prior chat. | Same-thread resume and a simulated executor-name change are not independent-session acceptance. |
| 10b. Another physical device/independent account | Developer and next executor | GitHub/Markdown references; no distributed coordinator/lease | No current live run; E4's two API instances are mocked | **Unverified:** real two-device/account end-to-end workflow and permission isolation. | #14 closure is scope retirement, not evidence. Do not sync live database/chat/private queue. |
| 11a. Developer accepts, checks current head and explicitly authorizes merge/Issue closure | Developer decides; executor uses gh/Git | Skill B Work/delivery/authority boundaries; no CLI merge/closure command | E9 guidance; current PR intentionally remains draft/unmerged | **Unverified:** executed acceptance→current-head recheck→merge→acceptance-based Issue closure in this lifecycle. | A developer's illustrative quote grants no permission here. #14's not-planned closure is not this acceptance branch. |
| 11b. Later release and durable reviewed knowledge | Developer authorizes release; project release process/reviewed Markdown | Skill B authority/data boundaries; versioned repository documents | This document/PR changes are reviewable artifacts; no release run in this task | **Verified:** documentation can be committed/reviewed locally. **Unverified:** an accepted merge/release and next-feature cycle in this lifecycle. | No automatic release, knowledge approval or publication. Existing historical releases do not validate the current Skill. |

## Gaps, boundaries and maintenance

The missing delivery/handoff/merge/release observations above are **evidence gaps**, not a reason to run them without authorization or add automation. Optional CLI boundary cases are mostly mock API/fault injection with real local filesystem code; they are not actual Codex invocations of every utility. Historical Skill B matched E2 at B50 (without turning A's historical executions into B reruns), and the current Skill has since been modified by #33–#39 so earlier E1 Codex runs are historical baselines rather than proof of compliance with the updated Skill. The four commits after `173fcb3` changed runtime/test behavior without a new Codex run; use their B50 test evidence, not the old 98-test result, for those capabilities.

Real GitHub metadata reads and PR #30 maintenance do not exercise complete live pagination, all permissions, outage recovery, multiple accounts/devices or Project A. Existing optional overlap workflow startup failures remain a separate unresolved limit; passing secret-free regression CI does not validate that workflow or provider calls. #20's nested-index defect remains open. Queue idempotency is not exactly-once delivery, and task assignment is not a lease.

When changing this document, keep the scenario explicitly hypothetical, update the checked implementation/Skill revision and every affected evidence row, and distinguish commands/declarations from observed effects. Link new authorized evidence rather than inventing a passing result. Preserve raw local transcripts/user data and original untracked work; do not publish credentials or raw reasoning. Maintain the [capability index](capabilities.md), README entry and packaged document references together. A future real GitHub, model, handoff, merge or release validation needs its own environment, cost and side-effect authorization. This update changes no runtime behavior and grants none of those permissions.
