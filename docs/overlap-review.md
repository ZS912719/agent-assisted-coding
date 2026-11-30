# Feature overlap review

The checker exports pinned Git commits as text, invokes OpenCode V2 in a fresh foreground
private server, validates the response, and writes a report. It does not initialize SQLite.
It checks for behavioral overlap; similarity alone does not establish duplicate functionality.

## Configure

Install a compatible OpenCode V2 with `run --standalone --format json`, and verify `run --help`.
Copy [the configuration](../examples/overlap-config.json) into ignored `.local/`, choose an
explicit provider/model, and set its `*_API_KEY` environment variable privately. On Windows
replace a `.cmd` shim with the actual executable or Node entry-point argv. Only the chosen
provider key is passed to the review process; desktop authentication/configuration is not reused.
See [OpenCode CI](https://opencode.ai/docs/cli/commands/) and
[V2 permissions](https://opencode.ai/docs/permissions/). No model is selected automatically.
For the selected DeepSeek V4.1 Flash model, use [the DeepSeek example](../examples/overlap-deepseek.json)
and `DEEPSEEK_API_KEY`. The catalog ID is `deepseek/deepseek-flash`.

Install this package or run `python -m agent_knowledge.overlap` from a source checkout.

```powershell
ak github --repo OWNER/REPO call get_task --input examples/github-task.json > .local/task.json
ak-overlap --repo OWNER/REPO --checkout . --mode task --base HEAD --subject .local/task.json --config .local/overlap.json --destination .local/task-review-1
ak-overlap --repo OWNER/REPO --checkout . --mode pr --base BASE_SHA --head HEAD_SHA --subject .local/pr.json --config .local/overlap.json --destination .local/pr-review-1
```

For a complete task preflight, include `related_work` output in the subject JSON as well as
the task. The Actions preparer does this automatically. A local PR subject should include PR
number/title/body, linked Issue requirements and related open work. Subject contents are bound
by a SHA-256 digest so a task edit cannot reuse an earlier conclusion silently.

## Reports and authority

Every destination must be new. `report.json`, `summary.md`, `manifest.json`, and `execution.json`
are private run receipts. The execution file exists only if a provider was invoked.
`response-format.json` records event counts, invalid line numbers and message counts without
model text or source snippets. Parsing ignores blank lines and uses only the last assistant
message/step; earlier narration and tool results cannot become the final report. Do not retry
an uncertain or timed-out model run automatically. Exit 0 means a complete advisory report,
including possible overlap; exit 2 means incomplete or invalid input. Neither means tests passed.

Reports bind repository, mode, exact base/head commits and subject digest. They contain status,
checked paths, limitations, and findings with behavioral differences, recommendations and
base/head evidence. Paths and line numbers are checked against the snapshots. A finding requires
an existing base reference. No-overlap findings mean only that none were found in checked scope.
The validator verifies references and structure, not the truth of the model's reasoning.

The reviewer finalizes through a single-purpose `overlap-report` MCP server in its temporary
workspace. Its `submit_report` tool validates the same bindings and evidence, redacts known
credentials, and writes only the fixed `accepted-report.json` file. Identical submissions are
idempotent; conflicting replacements are refused. A validated tool submission is authoritative
even if the final assistant text is prose. `report-source.json` identifies tool submission versus
the backward-compatible final-JSON fallback. A failed/timed-out process remains incomplete.
This ephemeral sink is separate from the four read tools in the GitHub onboarding connection.

OpenCode receives only isolated text snapshots, input metadata, a manifest and fixed instructions.
Repository configurations and instructions are renamed with `.txt` and are not executable setup.
The process receives a fresh HOME/XDG configuration and no GitHub token. The generated V2 policy
denies tools except reading, globbing, searching and the one report-submission tool. It does not
run tests, edit source, post comments, claim tasks, approve knowledge or merge PRs.

## Limits

Use a dedicated runner/account without machine-wide OpenCode plugins or overriding policies.
Tool permissions are not an OS sandbox; the CLI and provider remain trusted components. Model
requests consume provider quota. Source text is sent to the configured provider. Oversized
snapshots/diffs fail explicitly; binary, symlink and oversized individual files are omitted and
listed in the manifest. Uncommitted working-tree changes are excluded. Git blobs are exported
directly so `export-ignore` attributes cannot hide source from inspection. Export limits are
15 MB of selected blobs, 500 KB per file and 300 KB diff. Inspect tests independently for equivalence.
Actual two-device operation, provider credentials and model output quality need live validation.
