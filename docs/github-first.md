# GitHub-first collaboration

Use Issues for tasks, PRs for delivery, and [the capability index](capabilities.md) plus decision
records for durable context. [Decision 0001](decisions/0001-github-first.md) defines authority,
and [Decision 0002](decisions/0002-two-plugin-architecture.md) plus
[the two-plugin architecture specification](two-plugin-architecture.md) define the target split
between `local-execution`, `github-collaboration`, and `sync-coordinator` (tracked in Issues #9–#14).
The existing local knowledge host remains available as a separate mode.

## Agent instructions

1. Read the assigned Issue, acceptance criteria, execution assignment, related work and current
   repository instructions. An Issue assignment does not authorize unrelated work.
2. Read the capability index and relevant decision records at a recorded Git revision. Inspect
   actual callers, configuration, implementation and tests. Search open Issues and PRs.
3. Perform the task overlap check. Show possible reuse and uncertainty before development.
4. Confirm one explicit executor. Report worker and device names without local paths or secrets.
   There is no distributed claim lock; do not infer ownership from a progress comment.
5. Implement in a branch and open a linked PR. Record validation and update shared Markdown.
6. Perform PR overlap review against exact base/head commits. Report evidence and differences;
   a model verdict alone cannot prove equivalence or authorize merging.
7. Publish concise stage summaries and blockers. Preserve useful conclusions as reviewed docs.
   A handoff names the next executor and reconciles unfinished work before starting elsewhere.

## Human workflow

Create a task using the Team task form. Assign an accountable GitHub user and name one execution
worker/device in the Issue body. Use the vocabulary `todo`, `in_progress`, `blocked`, `in_review`,
and `done` in progress summaries. Labels/Projects may mirror these states but are not required.
Update one summary per task rather than posting heartbeat comments. Use explicit handoff comments
or mentions only when someone needs to act. A delivered PR does not imply it has been merged.

On a second device, clone/fetch the same repository, configure its own credentials, read the
same Issue and versioned context, and inspect its execution assignment before starting work.
Never synchronize SQLite/WAL, credentials, or live model sessions through Git.

## Install and connect the lightweight tools

Python 3.12+ is sufficient for collaboration-only operation (`ak-github`); no Git checkout, extra runtime packages, or SQLite setup are needed.
Install independently with `python -m pip install --no-build-isolation --no-deps ./packages/shared-contracts ./packages/github-collaboration`, use `python -m pip install -e .`, or use the existing npm launcher (`ak-github` / `bin/ak-github.cjs`) from this checkout.
Set `GH_TOKEN` (or `GITHUB_TOKEN`) privately in the executing process. Give it repository `Contents: Read`, `Issues: Read`, and `Pull requests: Read` access; progress publishing additionally needs `Issues: Write`. Each person
uses their own identity. Do not copy a workstation's credential store to another device.

```powershell
ak-github --repo OWNER/REPO methods
ak-github --repo OWNER/REPO call list_tasks --input examples/github-list.json
ak-github --repo OWNER/REPO call get_task --input examples/github-task.json
ak-github --repo OWNER/REPO call get_context --input examples/github-context.json
ak-github --repo OWNER/REPO call get_knowledge_reference --input examples/github-knowledge-ref.json
ak-github --repo OWNER/REPO --allow-writes call report_progress --input examples/github-progress.json
```

`python -m agent_knowledge_github` implements the standalone process-free `ak-github` surface (7 read-only tools, 8 with `--allow-writes`; see [the GitHub collaboration guide](github-collaboration.md)). Legacy `ak github` (`python -m agent_knowledge.github_tasks`) remains available as a deprecated `4/5`-tool compatibility wrapper (`0.1.0 -> 1.0.0`).
Reads and default writes in `ak-github` do not create `.local/` or SQLite files; `get_context` and `get_knowledge_reference` read committed revisions directly via the GitHub REST API without launching local `git`. API pagination is consumed fully; GitHub lists can still change while pages are being read. Progress uses one marker per task and authenticated author; repeated identical updates never write, and a distinct explicit operation ID receives a `rejected_duplicate` receipt. It never edits another author's summary. Concurrent first writes can create duplicate comments; subsequent writes refuse ambiguity for manual reconciliation. Network failures after writes are uncertain: use [the sync coordinator](sync-coordinator.md) (`ak-sync`) or inspect remote comments before explicitly retrying.
Non-sensitive receipts are written only when `--receipts-dir` is explicitly configured (or in legacy `.local/github-receipts/` via `ak github`) and contain references, not credentials.

For any stdio MCP client (such as Claude Code, Codex CLI, Antigravity, DeepSeek Harness, or
OpenCode V2), merge the `github-team` local stdio entry into private untracked client
configuration, replacing placeholders with the real Python executable and absolute checkout path.
Keep unrelated configuration intact. For example, JSON-based MCP host configs use:

```json
{
  "mcp": {
    "servers": {
      "github-team": {
        "type": "local",
        "command": ["ak-github", "--repo", "OWNER/REPO", "mcp"],
        "disabled": false,
        "codemode": false
      }
    }
  }
}
```

On Windows, use an executable Python entry point (`python -m agent_knowledge_github ...`)
instead of a `.cmd` shim. Python must have `agent-knowledge-contracts` and `agent-knowledge-github`
installed (or run via `node bin/ak-github.cjs`). Inherit authentication from
the parent process; never commit token values. Add `--allow-writes` before `mcp` only when
progress publishing has been authorized. Read-only discovery exposes 7 tools; writable mode
adds `report_progress` (8 tools). This mode does not change existing local MCP settings or work approvals,
and does not require OpenCode or local Git.

Use [the overlap checker](overlap-review.md) for local review and
[Actions integration](github-actions.md) for task-ready and PR automation. CI review is separate
from development execution and never claims ownership of the task.
