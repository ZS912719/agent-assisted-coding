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
