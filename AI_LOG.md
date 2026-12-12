# AI task log

This log records reproducible prompts and outcomes for work from this task onward. Earlier implementation prompts and results remain in `docs/implementation-prompts.md`; this file does not reconstruct missing historical entries.

## Refresh the README and GitHub description — 2026-12-08

### Reproducible prompt

> Inspect the working tree and compare the active branch with origin before making changes. Commit and push authorized changes, refresh the English README and GitHub repository description to describe the implemented local-execution and process-free GitHub collaboration plugins, the separate receipt synchronization component, and commit-pinned shared knowledge. Retain the explicit limitation that Issue #14 real two-device acceptance is pending. Update installation/run guidance, architecture and technology choices using repository-relative paths. Record this task in AI_LOG.md and docs/implementation-prompts.md, and update ignored LOCAL_PROGRESS.md in Chinese. Work only on feat/two-plugin-completion; leave .specstory/ untracked, do not modify runtime code, publish knowledge, open a PR or merge main. Commit the documentation as one focused English Conventional Commit and push the branch. Update and verify the repository description.

### Inspection and approach

- The existing implementation at `dba556d0201a263d104a76144e0be84cad61c754` already matched origin; there were no pending tracked implementation changes to commit. `.specstory/` was the only untracked directory and remains excluded from staging.
- README text still called the extraction a target/planned architecture. Checked package metadata, CLI parsers, npm launchers and the acceptance record before revising those claims.
- Added component-specific installation/startup examples and clarified that synchronization consumes exported receipts rather than depending on the local execution implementation or a live shared database.
- Updated and read back the repository description: `Two MCP plugins for local agent execution and process-free GitHub collaboration, with offline receipt synchronization and commit-pinned team knowledge.`

### Results and validation

- README now describes implemented components, component-specific installation/startup, receipt-file handoff, compatibility and the still-open #14 real two-device acceptance boundary.
- Relative README links resolve, no machine-specific absolute paths were found, and `git diff --check` passes.
- CLI smoke checks passed for `ak-local --help`, the seven read-only `ak-github methods` schemas and empty `ak-sync status`, through the repository's npm launchers. These checks did not invoke providers or make GitHub API calls.
- `npm.cmd test`: 5/5 passed. `npm.cmd run test:package`: 1/1 passed, including installed-archive documentation links.
- Python runtime code was unchanged; the earlier 38-test/2-subtest acceptance run and 91-test regression run were not repeated for this documentation-only task.
- The documentation and prompt log are prepared for one focused commit on `feat/two-plugin-completion`; the remote description is already verified. Push confirmation is checked after committing. `.specstory/`, local state, credentials, the knowledge branch and `main` are outside the publication scope.

## Fix clean CI build prerequisites before merging PR #15 — 2026-12-08

### Reproducible prompt

> Merge feat/two-plugin-completion into main after recording remaining assumptions and trade-offs. If hosted checks fail because the offline prefix-install tests cannot import setuptools.build_meta, apply the explicitly authorized minimal CI dependency correction in the same PR, verify Linux and Windows checks pass, and then merge. Preserve the focused commit history and leave Issue #14 open for real two-device acceptance. Do not call paid models, publish local knowledge or stage .specstory/.

### Diagnosis and implementation

- PR #15 run `47941647198` failed on both Ubuntu and Windows: 124 passed, 3 failed, 2 subtests passed. The same three independent-install tests use `--no-index --no-build-isolation`; the fresh Python 3.12 test environment lacked `setuptools`, even though the root package's isolated build environment had installed it temporarily.
- Added `setuptools>=68` to the optional `test` dependencies, matching the declared build-backend requirement. The existing CI command `python -m pip install -e ".[test]"` now installs the backend in the test interpreter. Runtime dependencies remain unchanged. No test is skipped or weakened.
- Updated README development prerequisites. Local validation and the subsequent hosted checks are recorded in [PR #15](https://github.com/ZS912719/agent-knowledge-management/pull/15); merging is conditional on both hosted regression jobs succeeding.
- Local checks: the three independent prefix-install tests plus `tests/test_github_ci.py` passed (**11 passed in 103.94s**); metadata inspection confirms the test extra supplies the declared build backend and runtime dependencies remain empty. `git diff --check` passed. This local interpreter already had setuptools, so the clean hosted rerun remains the decisive verification of the missing-dependency correction.

### Isolate CI's test interpreter from the base interpreter

- Hosted rerun `47942704424` successfully installed setuptools, then revealed that all three negative-import probes could import `agent_knowledge` from the aggregate editable installation in the base interpreter. The backend correction worked; the CI environment still did not match the clean-base assumption of the component-isolation tests.
- Added a cross-platform Python workflow step that creates `.venv` and exports its script directory through `GITHUB_PATH` before test dependency installation. Root application and test dependencies now live in that virtual environment; the base interpreter used by the existing isolated probes remains clean. Test assertions and product code are unchanged.
- This follow-up stays within the user's explicit CI-fix-and-merge authorization. Hosted results remain recorded in PR #15; no failing check is bypassed.
- Local self-check executed the exact workflow setup script in a temporary directory, verified the virtual environment and exported interpreter path, and confirmed the aggregate application was absent there. `tests/test_github_ci.py` passed (8 tests); `git diff --check` passed.

## Publish the post-extraction GitHub collaboration overview — 2026-12-10

### Reproducible prompt

> Push the existing local commits. Rewrite the remote repository description and README to explain the current plugin functionality and the problems it solves now that local multi-agent execution is separate. Push fix/issue-18-truthful-op-evidence independently, and update README on main without merging that fix. Reuse Issue #22, preserve .specstory/ and private state, and keep physical two-device acceptance explicitly pending.

### Changes and results

- Pushed the existing Issue #18 commits ce7df93, 3931bea and 8433002 to their own remote branch. Main remains independent of that runtime repair.
- Rewrote README around cross-device task/context handoff, commit-pinned knowledge, offline receipt synchronization and optional advisory overlap review. Added the current tool table, supported installation and MCP configuration, usage, architecture, technology choices and repository layout.
- Replaced removed local module/test references in the capability index with current component ownership. Updated the MCP onboarding prompt to agent_knowledge_github and seven/eight-tool discovery.
- Prepared the concise remote description: GitHub collaboration MCP plugin for cross-device task handoffs, commit-pinned team knowledge, offline progress synchronization, and advisory feature-overlap review.
- Relative-link, path and obsolete-command checks passed. Seven-tool discovery, Node runtime checks, sync status and overlap CLI help passed. npm launcher tests: 5 passed; offline archive installation and document checks: 1 passed. git diff --check passed.
- Full Python regression was not repeated for prose-only changes. No runtime source, secrets, GitHub progress data or provider settings changed. Paid models and physical two-device/multi-account acceptance were not run. Issue #14 and runtime repair Issues remain separate work.
- Publication uses one focused English Conventional Commit on main. The remote description and exact branch heads are read back after publication. The local knowledge topic/index update stays on the private local vault branch.

## Rename repository and public README identity — 2026-12-10

### Reproducible prompt

> Adopt github-agent-collab as the repository name. Rename the GitHub repository and update README. Publish the focused metadata/documentation change on main, preserve existing package/import/CLI identities, keep Issue #18 independent, and retain private knowledge locally.

### Results

- Created Issue #23 and assigned ZS912719 using the user's default assignment preference. No duplicate rename task or open PR was found; target repository lookup returned 404 before rename.
- Renamed ZS912719/agent-knowledge-management to ZS912719/github-agent-collab through gh and updated local origin to the new HTTPS URL. Read-back confirmed the new remote identity and the existing functional description.
- Changed README title/opening to GitHub Agent Collab, updated its Issue links, and documented retained package/command identities. Updated package.json repository metadata, active capability links and MCP onboarding target.
- README/current-link and metadata assertions passed, git diff --check passed, npm launcher 5/5 passed, and offline package installation/document checks 1/1 passed. Full Python regression was not repeated for this name/link-only change.
- Historical records and fixture repository strings remain as historical/test data. The local checkout directory and runtime behavior are unchanged. Existing branches and the independent Issue #18 fix are preserved; no merge or private-knowledge publication was performed.


## Reject duplicate progress without writing — 2026-12-10

### Reproducible prompt

> Apply a minimal Issue #18 fix: if content is identical, do not write; reject the new operation and return a receipt. The user confirmed that rejection ends the queue item without automatic retry or human action. Preserve same-operation idempotency and existing timeout, author, ambiguity and stale-result protections. Keep the initial release scope fixed.

### Approach and results

- Fetched origin, compared main with the existing Issue #18 repair, and checked open PRs (none returned). Used a new branch from origin/main at 747ce70; the old PATCH-on-new-ID branch remains intact.
- Return rejected_duplicate with actual and requested operation IDs for duplicate content, preserving the remote comment. Add the receipt enum and terminal queue handling; record only verified matches and expose the outcome in the run summary.
- Update contract/usage documentation and the reproducible prompt at docs/prompts/2026-12-10-issue-18-reject-duplicates.md. Older receipt validators need the new enum value. No extra remote rejection comment is posted.
- Initial regression: 78 Python tests and 25 subtests passed; npm launcher tests passed 5/5. Final checks after documentation and parser cleanup are recorded below.
- No live API writes, model calls, physical two-device checks, merge, or private knowledge publication were performed.

Final validation: after parser cleanup, the four affected Python suites passed 35 tests and 4 subtests; npm offline package validation passed 1/1; git diff --check passed. The earlier full run passed 78 tests and 25 subtests. No failing checks were bypassed.

## Expand README installation guidance — 2026-12-10

### Reproducible prompt

> Document plugin installation clearly in README, including the dependency list, command-line installation, and prompt-based installation. Scope confirmed by the user: cover this repository's collaboration plugin and optional synchronization CLI, link the external local execution plugin, edit local files only, explain failures and missing prerequisites honestly, and do not change client configuration or publish anything.

### Approach and results

- Compared current remote branch heads through the GitHub connector after Git/gh networking failed DNS resolution. The active branch remains fix/issue-18-reject-duplicate-progress at c76604c, matching its remote; remote main remains 747ce70. No checkout or unrelated runtime changes were made.
- Searched related installation Issues and open PRs; Issue #22 is closed and no open PR exists. The user's local-only boundary excludes creating a new remote Issue or publishing this documentation.
- Traced package metadata, CLI parsers, npm interpreter discovery and archive checks. Expanded README with required/optional dependencies, isolated Windows and POSIX installation, optional sync/development installs, private authentication, MCP setup, npm source/archive usage, a copyable installation prompt, and troubleshooting.
- Kept installation separate from physical two-device acceptance. No credentials, host settings, models, live GitHub writes, or private knowledge publication are part of this task.
- Validation: README relative links, absence of machine-specific absolute paths, fenced blocks, declared Python/build prerequisites, both npm runtime checks and seven-tool discovery passed. `npm run test:package` passed 1/1, exercising offline archive installation, packaged documentation links and CLI discovery. `git diff --check` passed.
- The existing .venv lacks agent_knowledge_github and agent_knowledge_sync; direct module probes returned module-not-found. No package installation was performed into that environment. Fresh pip installation, macOS/Linux commands, client reload and authenticated GitHub reads were not executed. The first path-scan helper falsely matched HTTPS URLs as drive paths; excluding URLs corrected the helper and the check passed without a README change.
- Changes remain local and uncommitted as documentation file edits; no remote Issue, commit publication, PR or configuration mutation was performed.

Follow-up authorization: the user requested commit/push to main and release v0.1.0, explicitly including the existing Issue #18 fix. Installation documentation is committed separately; subsequent version/build/release work is tracked in Issue #25. Earlier local-only boundaries describe the preceding documentation task.

## Publish GitHub release v0.1.0 — 2026-12-10

### Reproducible prompt

> Commit and push the installation documentation to main, build packages and create release v0.1.0. Confirmed scope: also merge the existing Issue #18 duplicate-rejection fix; unify this repository's Python/npm package versions at 0.1.0; publish a GitHub Release with source and installation artifacts; stop publication if validation fails; do not publish to PyPI/npm registries.

### Approach and pre-merge assumptions / trade-offs

- Fetch/compare remote branches, search Issues/PRs and inspect tags/releases before edits. No matching release exists; track release work in Issue #25, assigned to ZS912719 by the existing user preference. The user explicitly selected the existing Issue #18 fix for delivery.
- Preserve c76604c as its own runtime-fix commit; commit installation docs separately as 0779e19. Align root/component metadata, dependency ranges, package constants, MCP server versions, user-agent and active deprecation wording to 0.1.0. Keep historical records and contract schema 1.0 unchanged.
- This first release renumbers previously unreleased development metadata from 0.2.0 to 0.1.0; existing development environments must explicitly install the selected version rather than assume an upgrade chooses it. Component dependencies now require >=0.1.0,<0.2.0. The external execution plugin has its own lifecycle and should use a separate environment.
- Aggregate and component wheels contain overlapping module files and are alternative installation modes. Validate them in separate fresh environments. No OS-specific executable or Python interpreter is bundled; users still need Python 3.12+ (and Node 22+ for npm).
- Include the authorized Issue #18 terminal rejected_duplicate receipt status. Older receipt consumers may need updating. Synchronization remains single-operator and does not guarantee distributed exactly-once behavior.
- Physical two-device/account acceptance (#14), nested index links (#20), paid providers and live client reload remain outside this release's verification. No merge or publication claims those checks passed. Keep .specstory/, private queues, credentials and the local vault out of artifacts.

### Build and verification

- `.venv/Scripts/python.exe -m pytest -q`: 78 passed, 25 subtests passed in 43.24s. `npm test`: 5/5 passed. `npm run test:package`: 1/1 passed (offline packed install and documentation links).
- Build from a staged copy of `git ls-files`, excluding private/untracked state, with `python -m build --sdist --wheel --no-isolation --outdir ARTIFACTS PACKAGE` for the root and three component packages; use `npm pack --json --ignore-scripts --pack-destination ARTIFACTS` for the npm archive. Build tools were installed only in the project virtual environment.
- Initial default build failed while constructing a wheel from an automatically expanded sdist on Windows. Explicit separate sdist/wheel construction succeeded. An initial sdist-rebuild probe hit sandbox pip-cache access; rerun uses private local TEMP/TMP/TMPDIR and `pip wheel --no-cache-dir --no-index --no-deps --no-build-isolation`. An npm JSON helper was corrected to accept npm's object response as well as an array; no package code changed for these environment/helper corrections.
- Remaining exact artifact and hosted-check outcomes are recorded in the release evidence below; publication is gated on successful checks.

Artifact verification before main integration: all four sdists rebuilt wheels successfully. Four wheel and four sdist metadata records report 0.1.0; component dependency ranges match >=0.1.0,<0.2.0. Separate fresh virtual environments installed component wheels and the aggregate wheel offline; `pip check`, seven-tool discovery, sync CLI startup, imported versions and MCP initialize version passed in both. The npm tgz metadata/version and private-state exclusions passed. Final release artifacts are regenerated from the committed revision before upload; hosted Linux/Windows checks remain pending at this point.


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

Acceptance review of PR #30 (`173fcb3`) identified four blockers (B1–B4) plus minor cleanup items:
- Restored internal `ProgressService.get_pull_request()` for `pr:<num>@<sha>` freshness checks, validated PR numbers in `_check_target_freshness()`, and classified PR `404` during reconciliation as `conflict_stale_revision`.
- Extracted `validate_progress_payload()` to fail invalid `progress publish` inputs locally before `verify_write_identity()` or `backup_receipts()`, and mapped `unavailable_offline` in `outcome_exit_code()` to exit code `3` for `knowledge proposal check`.
- Hardened `SyncQueueStore.validate_existing()` against non-JSON files, subdirectories, wrong entry types in `items/`/`proposals/`, and non-dict `sequence.json`; routed `supersede_pending_intents()` through `item_path()`; added `SyncCoordinator.prepare_handoff_receipts()` to reject `index.json` traversal/symlinks and cross-repository `sync ingest` / `knowledge proposal queue` inputs before backups.
- Removed stale `ak` `bin` entry from `package-lock.json`, removed dead `ReportTools.schemas()` and unused `argparse`, and updated stale command/client text in `docs/overlap-review.md`, `docs/github-actions.md`, and `docs/sync-coordinator.md`.
- Verified `100 passed, 25 subtests passed` (`--ignore=tests/test_agent_scenarios.py`), `7 passed` (`tests/test_agent_scenarios.py`), `npm run test:package` `1/1 passed`, and `git diff --check origin/main...HEAD`. No Codex rerun, workflow edit, merge, or release was performed.

## Maintain the complete collaboration lifecycle and evidence map — 2026-12-11

Prompt: Incorporate the developer-authorized eleven-act single-repository lifecycle scenario into maintained documentation. Map every stage and exception to the responsible actor, current implementation/commit, actual test/event/CI evidence and environment, and Verified / Simulated only / Unverified proof objects. Compare the final Skill with actual Codex evidence without treating earlier Skill A as a complete B rerun. Preserve valid functionality, user data and untracked work; update draft PR #30 without merging, releasing, extra paid APIs or real GitHub test data.

Approach: Checked current local/remote head b50a96cacb9fe8787d3da8cc3ebe21c4fb358a48, existing Issues/PR and both CI workflows. Added docs/collaboration-lifecycle.md with the explicitly hypothetical eleven-act narrative, 32 stage/exception rows, and revision-bound evidence sources. Linked it from README and capabilities, shipped it and the existing public Codex report in the Skill-only archive, and extended installed-link verification to both. Runtime and Skill files are unchanged. Reused the existing #27 documentation / #29 evidence scope.

Evidence boundaries: B50 secret-free Ubuntu/Windows CI each passed 107 tests and 25 subtests plus the archive check (run 48677881393). Actual Codex report records 24 scenario turns, including two policy-blocked turns and one quota failure excluded from passes. Skill B digest remains 9f10ebe625b36274d5bee5976e3d89eb7cce0ff0889efbea7212b07361813068; earlier A branches are historical. Newly documented gaps include actual Codex continuation during GitHub outage, draft-PR delivery in the evaluation, independent-session/device handoff and acceptance/merge/release. Optional Feature overlap review at B50 is startup_failure (48677877113), not a green model check. No new model execution, real fixture write, data migration, workflow repair, merge or release.

Documentation validation: npm run test:package passed 1/1 (15.11s), including real offline archive installation and links to the lifecycle and public behavioral report. Local structural/link checks passed for 11 acts and 32 evidence rows, README local-path exclusion, unchanged Skill B digest and runtime baseline. git diff --check passed. These checks do not rerun Codex or establish live lifecycle behavior; final documentation-head CI will be linked in PR #30.

## Add prompt and command-line Skill installation to README — 2026-12-11

Prompt: Include installation guidance in README through a prompt or command line. Developer confirmed Codex as the primary client with generic guidance for others. Preserve existing Skills on conflict; do not install/configure the actual client or change runtime functionality.

Approach: Reused no open task (#20 is unrelated), created #31 assigned to ZS912719 and verified it. Checked local/remote main after PR #30 merge. Added project-scoped .agents/skills installation prompt, PowerShell and POSIX command blocks with explicit conflict/download guards, full-folder copy and source revision output, verification/invocation, host-qualified gh authentication and generic client fallback. Linked current official Codex Skill documentation (https://learn.chatgpt.com/docs/build-skills); updated optional Python instructions to obtain their own root checkout now that the base Skill installation is independent. No runtime, Skill content, credentials, real client settings or user data changes.

Validation: Executed both exact README shell blocks with only the source URL replaced by an isolated real local Git fixture. Each copied all three Skill/reference files exactly, printed its source commit, refused a repeated installation while preserving user content byte-for-byte, and stopped a failed clone before creating the destination. PowerShell was real pwsh; POSIX was Git Bash on Windows, not native Linux/macOS. Initial checking hit Python's default GBK decoding of PowerShell output; corrected the ignored checker to UTF-8 and reran successfully. README links/fences/machine-path checks passed. npm run test:package passed 1/1 (13.70s), exercising offline archive installation and links. No actual prompt-driven agent installation, Codex discovery, native Linux/macOS or other-client end-to-end acceptance was run. No model or live GitHub test-data writes, global installation, merge or release.


## Refresh renamed repository overview — 2026-12-11

Prompt: The remote repository has been renamed. Directly rewrite its GitHub description and the corresponding README to describe what the project is and what the current code implements. Omit development history. Do not prepare a plan or create an Issue.

Approach: Verified the canonical repository as ZS912719/agent-assisted-coding and fetched origin; local main matched origin/main at d7806e6. Inspected the Skill, CLI dispatcher, package metadata and utility documentation. Updated the README title, overview and installation URLs to the renamed repository, retained the implemented Skill identifier and CLI names, added utility examples, and replaced migration/release/Issue history with current architecture, usage and operating boundaries. Runtime and package metadata are outside this documentation change.

Validation: npm run test:package passed 1/1 after replacing a source-only scenario link with the packaged behavioral acceptance specification. README local links, fenced blocks, renamed repository URLs and machine-path checks passed; git diff --check passed. GitHub description was updated and read back successfully. Documentation-only change; Python/runtime tests were not rerun. No Issue or PR was created.


## Publish v1.0.0 release packages — 2026-12-11

Prompt: Acceptance passed. Produce the release and packages and tag v1.0.0. Confirmed publication scope: GitHub Release only, containing a Skill ZIP, npm TGZ, aggregate Python wheel and source archive. Do not publish to npm or PyPI.

Approach: Fetch and compare main and tags, verify the renamed repository and existing releases, align root/internal Python versions and npm metadata to 1.0.0 with internal dependency ranges >=1.0.0,<2.0.0, update the package repository URL, and document release package selection. Preserve Skill/CLI identifiers and data schemas. Build from tracked source, check archive contents, rebuild the source package, verify a clean offline wheel installation, and run offline regression/package checks before tagging and publishing. No new Issue or feature implementation.

Validation: Full offline Python suite passed 107 tests and 25 subtests in 77.19s; npm archive/install/link test passed 1/1. Built the aggregate Python sdist and rebuilt its wheel from that sdist. Verified archive versions, all bundled Python modules, CLI entry point, Skill ZIP contents, npm metadata, and exclusion of private state. A fresh virtual environment installed the wheel offline, passed pip check, reported 1.0.0 for all bundled libraries, and passed CLI help/read-only empty-sync smoke checks without creating state. Generated SHA256SUMS.txt for all four packages. Initial sandbox Git fixture permission errors and a Windows build-path failure were resolved by rerunning offline tests outside the sandbox and using a shorter source extraction directory. No model run, registry publication, data migration or user-state change. Remote publication is performed after this commit; read the release and CI for their final status.

## 2026-12-12 — #33

Prompt: Before scope confirmation for features, bug fixes and refactors, explain the existing business flow, data flow, transaction boundaries and module responsibilities. Limit analysis to affected paths and necessary dependencies. Use structured text, add Mermaid for complex flows and distinguish absent behavior from missing evidence.

Result: Updated Skill step 3, AC4 scenarios, the README example and GitHub-first workflow. No runtime changes.
