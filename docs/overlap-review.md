# Feature overlap review

> Current executable: [agent-collab](optional-tools.md). Legacy command examples below are historical and are not supported entry points. Retained data/algorithm policies still apply; use the current guide for invocation.

The checker exports pinned Git commits as text, calls the official DeepSeek Chat Completions API
(`https://api.deepseek.com/chat/completions`) directly from Python using standard-library HTTPS,
validates the response, and writes a report. It requires no SQLite database, Node.js runtime, or
third-party CLI harness. It checks for behavioral overlap; similarity alone does not establish
duplicate functionality.

## Configure

Copy [the configuration](../examples/overlap-config.json) (or
[the DeepSeek example](../examples/overlap-deepseek.json)) into ignored `.local/`, and set
`DEEPSEEK_API_KEY` privately in your process environment. Only the configured API key is sent in the
`Authorization: Bearer` header to the DeepSeek endpoint; `GH_TOKEN`/`GITHUB_TOKEN` and desktop
logins are never forwarded. The selected DeepSeek V4.1 Flash API model ID is `deepseek-flash`
([DeepSeek API documentation](https://api-docs.deepseek.com/news/news260910/)).

Install this package and invoke `agent-collab --repo OWNER/REPO review run ...` as documented in [optional utilities](optional-tools.md).

```powershell
ak github --repo OWNER/REPO call get_task --input examples/github-task.json > .local/task.json
ak-overlap --repo OWNER/REPO --checkout . --mode task --base HEAD --subject .local/task.json --config .local/overlap.json --destination .local/task-review-1
ak-overlap --repo OWNER/REPO --checkout . --mode pr --base BASE_SHA --head HEAD_SHA --subject .local/pr.json --config .local/overlap.json --destination .local/pr-review-1
```

Configuration fields allowed in `.local/overlap.json`:
- `model`: DeepSeek API model ID without provider-prefix slashes (for example `"deepseek-flash"`).
- `api_base`: clean `https://` endpoint URL (defaults to `"https://api.deepseek.com"`).
- `key_env`: environment variable name matching `[A-Z][A-Z0-9_]*_API_KEY` (defaults to `"DEEPSEEK_API_KEY"`).
- `timeout`: wall-clock review limit in seconds (`1..1800`, defaults to `300`).
- `max_steps`: maximum tool-calling turns (`1..40`, defaults to `20`).

For a complete task preflight, include `related_work` output in the subject JSON as well as
the task. The Actions preparer does this automatically. A local PR subject should include PR
number/title/body, linked Issue requirements and related open work. Subject contents are bound
by a SHA-256 digest so a task edit cannot reuse an earlier conclusion silently.

## Tools, reports and authority

The direct API loop exposes only four in-process functions over the pinned snapshot workspace:
`list_files`, `read_file`, `grep_files` (read-only over exported `base/` and `head/` `.txt` files),
and `submit_report` (backed by `agent_knowledge/_report.py`). It does
not execute repository code, run tests, edit files, post comments, claim tasks, approve knowledge,
or merge PRs. When DeepSeek returns `reasoning_content` alongside `tool_calls`, the loop preserves
it verbatim across tool-calling turns per DeepSeek's multi-turn specification.

Every destination must be new. `report.json`, `summary.md`, `manifest.json`, and `execution.json`
are private run receipts. `response-format.json` records step counts, tool call counts by name,
and finish reasons without retaining model text, `reasoning_content`, source snippets, or secrets.
Do not retry an uncertain or timed-out model run automatically. Exit 0 means a complete advisory
report, including possible overlap; exit 2 means incomplete or invalid input. Neither means tests
passed.

Reports bind repository, mode, exact base/head commits and subject digest. They contain status,
checked paths, limitations, and findings with behavioral differences, recommendations and
base/head evidence. Paths and line numbers are checked against the snapshots. A finding requires
an existing base reference. No-overlap findings mean only that none were found in checked scope.
The validator verifies references and structure, not the truth of the model's reasoning.

A validated `submit_report` call is stored in `accepted-report.json` inside the temporary workspace;
identical submissions are idempotent and conflicting replacements are refused. `report-source.json`
identifies `validated_tool_call` versus the backward-compatible `assistant_text` JSON fallback.
The internal report validator in `agent_knowledge/_report.py` remains available to the direct provider loop; the standalone MCP sink is removed.

## Limits

Model requests consume DeepSeek API quota, and exported source text is sent to the configured
`api_base`. Oversized snapshots/diffs fail explicitly; binary, symlink and oversized individual
files are omitted and listed in the manifest. Uncommitted working-tree changes are excluded. Git
blobs are exported directly so `export-ignore` attributes cannot hide source from inspection.
Export limits are 15 MB of selected blobs, 500 KB per file and 300 KB diff (PR diffs passed in the
initial prompt are capped at 80,000 characters; full lines remain readable via `read_file`). Inspect
tests independently for equivalence. Actual two-device operation, provider credentials and model
output quality need live validation.
