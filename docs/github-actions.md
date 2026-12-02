# GitHub Actions overlap checks

The [workflow](../.github/workflows/feature-overlap.yml) calls the shared Python CLI; it does
not start an MCP server or depend on an online developer workstation. The workflow file must
be in the default branch for manual/Issue triggers. Trusted tools come from the default branch
unless `OPENCODE_TOOLS_REF` pins an explicitly reviewed runtime commit in this repository.
This permits a workflow-only activation PR while the development line remains unmerged.
Set the pin to a full commit SHA after its secret-free checks pass; do not point it at PR input.

The separate `GitHub-first checks` workflow runs on pushes to `main` and `codex/github-first`,
and on PRs. It checks Python boundaries and npm packaging on Linux and Windows without a
provider key or model call. It can run before the overlap workflow is merged into `main`.

## Configure once

1. Enable Actions for the repository. Configure repository variable `OPENCODE_REVIEW_MODEL`
   as an explicit `provider/model` supported by OpenCode V2.
2. Set `OPENCODE_REVIEW_KEY_ENV` to that provider's expected environment name, for example
   `ANTHROPIC_API_KEY`. Store the value in Actions secret `OPENCODE_REVIEW_API_KEY`.
   API keys belong in secrets, not variables, Issue bodies, files, or chat messages.
   This repository selects DeepSeek V4.1 Flash: set `OPENCODE_REVIEW_MODEL` to
   `deepseek/deepseek-flash` and `OPENCODE_REVIEW_KEY_ENV` to `DEEPSEEK_API_KEY`.
   The display name `deepseek/deepseek-V4.1-Flash` is not the installed OpenCode catalog ID;
   [DeepSeek documents the API ID](https://api-docs.deepseek.com/news/news260910/) as `deepseek-flash`.
   For workflow-only activation, additionally set `OPENCODE_TOOLS_REF` to the verified runtime
   commit. Updating this pin is a deliberate release operation, independent of the PR being reviewed.
3. Use **Actions → Feature overlap review → Run workflow** and choose `task` or `pr` and its
   number. GitHub assignees are accountable people; execution assignment remains explicit.
4. For automatic task preflight, create/apply a `ready` label. For automatic PR checks, apply
   `overlap-review`. PR pushes rerun the check while the label remains. Label access is the
   trusted opt-in boundary; there is no model invocation on every arbitrary Issue submission.

The provider is selected by the operator. Local desktop subscriptions/authentication are not
assumed usable on a runner. The workflow pins OpenCode `@opencode/cli@2.3.2`, Node 22, Python
3.12 and official Actions at immutable commit SHAs. Update these deliberately with regression
checks. Provider calls consume quota; execution has a 300-second timeout and a 20-step agent
limit, not a monetary cap. Canceling a workflow cannot retract an already sent model request.

## Execution and publication

The read-only analysis job prepares an input packet containing the task/PR, related open work,
and linked local Issue references from the PR body (`#123`). Cross-repository requirements need
explicitly supplied context. It fetches exact base/head Git objects into a bare repository using
ephemeral credentials, then exports text blobs. It never checks out or executes PR code, loads
PR OpenCode plugins, installs PR dependencies, runs PR tests, or synchronizes live SQLite.
All executed Python comes from the trusted default-branch or pinned tools checkout. Provider setup is separate from task
authentication; the model process receives only the explicitly chosen provider key.

Missing model variables or the provider secret stop analysis with an actionable job summary
before source fetch or model installation. Publication runs only if a report artifact exists.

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
paths; repository access controls apply. Raw provider logs and credentials are not uploaded.
Publication uses a read-then-write freshness check, not an atomic transaction with a PR push;
every comment therefore names its exact commits. First-comment races require reconciliation
if duplicate summaries appear. No exactly-once execution or distributed lease is claimed.

## Reproduce and validate

Run the public CLI described in [overlap review](overlap-review.md) to reproduce a snapshot
review. The CI helper also provides `prepare`, `fetch`, `review`, and `publish` commands:

```powershell
python -m agent_knowledge.github_ci prepare --repo OWNER/REPO --mode task --number 1 --checkout . --directory .local/ci-input-1
python -m agent_knowledge.github_ci fetch --repo OWNER/REPO --mode task --number 1 --checkout .local/ci-source-1.git --directory .local/ci-input-1
```

Preparation/fetch need a read-capable `GH_TOKEN`; `review` uses `AK_REVIEW_MODEL`,
`AK_REVIEW_KEY_ENV` and `AK_REVIEW_API_KEY`. For personal local publishing, use the task CLI's
`report_progress` command; the CI publisher intentionally edits only GitHub Actions bot summaries.

Local checks use `python -m pytest -q`, `npm test` and `npm run test:package`. Tests simulate API
and provider boundaries; they do not prove provider credentials, report quality, hosted Actions
execution or independent-device operation. A real acceptance test requires creating a task on
device A, reading its exact context on device B, inspecting the overlap report, delivering a
linked PR, and verifying a new push supersedes the earlier report. Record actual results before
claiming the two-device workflow is accepted.

Use [the OpenCode onboarding prompt](prompts/opencode-github-onboarding.md) to connect another
device without changing provider defaults or starting work. A ready label and an MCP connection
do not establish an execution lease or replace explicit assignment.

## Repository deployment record — 2026-11-30

[Activation PR #5](https://github.com/ZS912719/agent-knowledge-management/pull/5) was explicitly
approved and merged as `3d6561d`. It adds only the review workflow to `main`; the larger runtime
development line remains on `codex/github-first`. Actions lists the review workflow as active.

The operator-controlled runtime pin is `a34e0974301ef03764ec3244f10f86280c009035`, which uses
a validated report-only MCP sink. Earlier rollout pins were `abd1f92` and `3f85d32`.
[Hosted checks](https://github.com/ZS912719/agent-knowledge-management/actions/runs/46505732380)
passed on Ubuntu and Windows, including the Python boundaries, npm launcher and offline package.
Configured variables select `deepseek/deepseek-flash` and `DEEPSEEK_API_KEY`. Labels `ready`
and `overlap-review` exist; default workflow permissions are read, with PR approval disabled.

The operator added Actions secret `OPENCODE_REVIEW_API_KEY` privately; only its name/presence
was inspected. To configure it on another repository, open [the new secret form](https://github.com/ZS912719/agent-knowledge-management/settings/secrets/actions/new)
while logged into the owner account, enter that exact Name and the DeepSeek API key in Secret,
then click Add secret. This is a repository Actions secret, not a personal account setting or
a repository variable. Never send its value in chat. Secret-free CI alone does not prove
provider authentication, model quality, or independent-device operation.

[End-to-end acceptance](https://github.com/ZS912719/agent-knowledge-management/actions/runs/46506098964)
passed analysis and publication for Issue #4 using DeepSeek. The artifact identifies the report
source as `validated_mcp_tool`; the report contains two advisory possible-overlap findings and
was [published to the Issue](https://github.com/ZS912719/agent-knowledge-management/issues/4#issuecomment-7290477675).
Two earlier text-output attempts correctly published incomplete results. Their diagnostics led
to the report-only submission channel, so valid report delivery no longer depends on final prose.
Independent-device operation and the automatic label trigger paths were not separately exercised;
this acceptance used manual task dispatch. No development, approval, publication grant or merge
was performed by the review agent.
