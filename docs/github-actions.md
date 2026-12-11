# GitHub Actions overlap checks

> Current executable: [agent-collab](optional-tools.md). Legacy command examples below are historical and are not supported entry points. Retained data/algorithm policies still apply; use the current guide for invocation.

The [workflow](../.github/workflows/feature-overlap.yml) calls the shared Python CLI directly and
invokes the official DeepSeek Chat Completions API via standard-library HTTPS. It does not require
Node.js, an external CLI harness, an MCP server, or an online developer workstation. The workflow
file must be in the default branch for manual/Issue triggers. Trusted tools come from the default
branch unless `REVIEW_TOOLS_REF` pins an explicitly reviewed runtime commit in this repository.
Set the pin to a full commit SHA after its secret-free checks pass; do not point it at PR input.

The separate `GitHub-first checks` workflow runs on pushes to `main` and `codex/github-first`,
and on PRs. It checks Python boundaries and npm packaging on Linux and Windows without a
provider key or model call. It installs the test extra in a dedicated virtual environment, leaving
the base Python interpreter free of the aggregate application for component-isolation probes.
The test extra supplies `setuptools` for the offline, non-isolated subpackage builds.

## Configure once

1. Enable Actions for the repository. Add repository Actions Secret `DEEPSEEK_API_KEY` containing
   your DeepSeek API key. API keys belong in secrets, not variables, Issue bodies, files, or chat
   messages.
2. Optionally set repository variables:
   - `REVIEW_MODEL` (defaults to `deepseek-flash`, matching DeepSeek V4.1 Flash's official
     [DeepSeek API model ID](https://api-docs.deepseek.com/news/news260910/)).
   - `REVIEW_API_BASE` (defaults to `https://api.deepseek.com`).
   - `REVIEW_TOOLS_REF` (optional full commit SHA pinning the trusted tools checkout).
3. Use **Actions → Feature overlap review → Run workflow** and choose `task` or `pr` and its
   number. GitHub assignees are accountable people; execution assignment remains explicit.
4. For automatic task preflight, create/apply a `ready` label. For automatic PR checks, apply
   `overlap-review`. PR pushes rerun the check while the label remains. Label access is the
   trusted opt-in boundary; there is no model invocation on every arbitrary Issue submission.

The workflow pins Python 3.12 and official Actions at immutable commit SHAs. Update these
deliberately with regression checks. Provider calls consume DeepSeek API quota; execution has a
300-second wall-clock timeout and a 20-step limit, not a monetary cap. Canceling a workflow cannot
retract an already sent model request.

## Execution and publication

The read-only analysis job prepares an input packet containing the task/PR, related open work,
and linked local Issue references from the PR body (`#123`). Cross-repository requirements need
explicitly supplied context. It fetches exact base/head Git objects into a bare repository using
ephemeral credentials, then exports text blobs. It never checks out or executes PR code, installs
PR dependencies, runs PR tests, or synchronizes live SQLite. All executed Python comes from the
trusted default-branch or `REVIEW_TOOLS_REF` checkout. GitHub authentication is kept out of the
model review step: `GH_TOKEN` is absent from its environment, and the model step receives only the
configured `DEEPSEEK_API_KEY`.

Missing `DEEPSEEK_API_KEY` or invalid `REVIEW_MODEL`/`REVIEW_API_BASE` stops analysis with an
actionable job summary before source fetch or model invocation. Publication runs only if a report
artifact exists.

A separate job receives Issues/PR comment write access and downloads the report artifact from
the same run. It validates target identity, subject digest, report references and current GitHub
base/head/task context before updating a bot-authored summary. Stale results are rejected, not
posted as current. Input timestamps and the workflow's own report comments are excluded from
the requirement digest; human comments and content changes remain relevant. Automatic mentions
in model text are neutralized. Status labels and execution ownership are not changed by review.

Possible-overlap reports are advisory and do not fail analysis solely because overlap was found.
Incomplete model checks fail analysis and remain in the job summary/artifact; they can be posted
when pinned input and manifest preparation succeeded. Setup/fetch failures can stop before a
publishable report exists. Do not configure this model verdict as proof of unique functionality
or automatically approve/merge PRs. Existing deterministic tests are independent checks.

Artifacts are retained for seven days and may contain private task descriptions and source
paths; repository access controls apply. Raw provider logs, `reasoning_content`, and credentials
are not uploaded. Publication uses a read-then-write freshness check, not an atomic transaction with
a PR push; every comment therefore names its exact commits. First-comment races require
reconciliation if duplicate summaries appear. No exactly-once execution or distributed lease is
claimed.

## Reproduce and validate

Run the public CLI described in [overlap review](overlap-review.md) to reproduce a snapshot
review. The CI helper also provides `prepare`, `fetch`, `review`, and `publish` commands:

```powershell
python -m agent_knowledge.github_ci prepare --repo OWNER/REPO --mode task --number 1 --checkout . --directory .local/ci-input-1
python -m agent_knowledge.github_ci fetch --repo OWNER/REPO --mode task --number 1 --checkout .local/ci-source-1.git --directory .local/ci-input-1
```

Preparation/fetch need a read-capable `GH_TOKEN`; `review` uses `AK_REVIEW_MODEL`,
`AK_REVIEW_API_BASE`, `AK_REVIEW_KEY_ENV`, and `AK_REVIEW_API_KEY`. For personal local publishing,
use `agent-collab --repo OWNER/REPO --allow-writes progress publish` (or plain `gh issue comment` in the base Skill); the CI publisher intentionally edits only GitHub
Actions bot summaries.

Local checks use `python -m pytest -q` and `npm run test:package`. Tests simulate API
boundaries; they do not prove provider credentials, report quality, hosted Actions execution or
independent-device operation. A real acceptance test requires creating/inspecting a task across
devices, reading exact context and overlap reports, delivering a linked PR, and verifying a new
push supersedes the earlier report. Record actual results before claiming the two-device workflow
is accepted.

Use [the GitHub onboarding prompt](prompts/github-onboarding.md) to connect another device with
the Skill and `gh` without changing provider defaults or starting work. A ready label and Skill
access do not establish an execution lease or replace explicit assignment.

## Historical deployment record — 2026-11-30 (prior harness)

Earlier activation PR #5 (`3d6561d`) and run `46506098964` exercised the prior `@opencode/cli`
wrapper before direct Python DeepSeek API integration replaced it in Issue #7.
