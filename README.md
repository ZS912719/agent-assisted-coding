# GitHub Agent Collab

GitHub Agent Collab is a GitHub collaboration MCP plugin for developers and AI agents working across devices. Use it to retrieve shared tasks, read the same versioned project knowledge, publish task progress, and check proposed work for overlap with existing code. The companion `ak-sync` CLI queues progress and execution receipts during GitHub outages and reconciles uncertain writes when connectivity returns. These tools reduce repeated context setup, duplicated implementation, and lost handoff information between sessions.

Local agent execution, mailboxes, and scheduling live in the separate [stop-being-a-humain-api](https://github.com/ZS912719/stop-being-a-humain-api) project. You can use this repository's collaboration plugin on its own.

The repository name is `github-agent-collab`. Python distribution names, imports, and the `ak-github` / `ak-sync` commands retain their existing names.

## What you can do

| Collaboration problem | Available functionality |
| --- | --- |
| A new device or session lacks the current task and delivery context | Read Issues, assignees, comments, related open work, and PR metadata through `ak-github`. Retrieve committed repository instructions before starting work. |
| Teammates use different copies of project knowledge | Resolve a dedicated knowledge branch to an immutable commit, then retrieve indexed documents with SHA-256 verification. Record the knowledge revision alongside the task and source revision. |
| Progress stays in one agent's chat or a GitHub write times out | Publish an own-author progress summary; use `ak-sync` to queue updates, read back uncertain remote effects, and surface conflicts for human reconciliation. |
| A proposed task or PR may duplicate existing functionality | Run the optional DeepSeek overlap reviewer against pinned source snapshots. Inspect its source references and advisory findings before deciding whether to reuse or extend existing code. |

### GitHub MCP tools

`ak-github` exposes seven read tools. Add `--allow-writes` to expose `report_progress` as the eighth tool.

| Tool | Purpose |
| --- | --- |
| `list_tasks` | List open Issues, optionally filtered by assignee. |
| `get_task` | Read one Issue, its comments, and a digest of its requirements. |
| `related_work` | List open Issues and PRs for overlap inspection. |
| `get_pull_request` | Read PR metadata, base/head revisions, and linked Issue numbers. |
| `get_context` | Retrieve committed repository instructions, capability index, and decision records. |
| `get_knowledge_reference` | Resolve a knowledge branch and its indexed document digests to one commit. |
| `read_knowledge_document` | Read a document at a fixed knowledge commit and optionally verify its digest. |
| `report_progress` | Create or update the authenticated author's task summary after write opt-in. |

Create and assign Issues, publish branches, and open PRs through GitHub or `gh`. The plugin supplies task/context access and progress reporting; it does not create execution ownership or launch local agents. See the [collaboration guide](docs/github-collaboration.md) for tool behavior and error handling.

## Install and run

### Python installation

Requirements: Python 3.12+ and pip. Run these commands from a source checkout. Collaboration and synchronization use the Python standard library at runtime. Git is needed to obtain a checkout, but their API operations do not invoke Git.

Install the collaboration plugin and its contracts:

```powershell
python -m pip install ./packages/shared-contracts ./packages/github-collaboration
ak-github --repo OWNER/REPO methods
ak-github --repo OWNER/REPO mcp
```

`methods` lists tool schemas without accessing GitHub. `mcp` starts a stdio server for your MCP host. These commands install the checked-out source packages; they do not depend on a public PyPI release.

To add the synchronization CLI:

```powershell
python -m pip install ./packages/shared-contracts ./packages/github-collaboration ./packages/sync-coordinator
ak-sync --repo OWNER/REPO --sync-dir .local/sync status
```

For overlap review and development tools, install the root package:

```powershell
python -m pip install -e ".[test]"
ak-overlap --help
```

Overlap review also needs Git, a configured DeepSeek API key, and a concrete task or PR target. Follow the [review guide](docs/overlap-review.md) and [Actions setup](docs/github-actions.md).

### Authentication and MCP connection

Configure `GH_TOKEN` or `GITHUB_TOKEN` in the launching environment. Each device uses its own credentials. Repository access needs Contents read, Issues read, and Pull requests read; progress publishing also needs Issues write. Keep credentials and device-specific host configuration private.

Configure your stdio MCP host with these command and argument values, adapting the surrounding configuration format to your host:

```json
{
  "command": "python",
  "args": ["-m", "agent_knowledge_github", "--repo", "OWNER/REPO", "mcp"]
}
```

Select the Python interpreter where you installed the packages. Enable progress publishing by inserting `--allow-writes` before `mcp` after authorizing writes. On Windows, use the Python executable rather than a `.cmd` shim. The [onboarding prompt](docs/prompts/github-onboarding.md) guides an agent through configuration and read-only verification.

For CLI calls, edit the example JSON files for your repository and task:

```powershell
ak-github --repo OWNER/REPO call list_tasks --input examples/github-list.json
ak-github --repo OWNER/REPO call get_task --input examples/github-task.json
ak-github --repo OWNER/REPO call get_context --input examples/github-context.json
ak-github --repo OWNER/REPO call get_knowledge_reference --input examples/github-knowledge-ref.json
ak-github --repo OWNER/REPO --allow-writes call report_progress --input examples/github-progress.json
```

### npm launchers

Node.js 22+ and Python 3.12+ are required. The npm archive includes the Python sources, so these launchers need no pip installation:

```powershell
node bin/ak-github.cjs --check-runtime
node bin/ak-github.cjs --repo OWNER/REPO methods
node bin/ak-github.cjs --repo OWNER/REPO mcp
node bin/ak-sync.cjs --repo OWNER/REPO status
```

To distribute the checked-out version to another device:

```powershell
npm pack
npm install --global ./agent-knowledge-0.2.0.tgz
ak-github --check-runtime
ak-sync --check-runtime
```

The package is private and is not published to the npm registry. It contains source rather than a Python runtime, credentials, or team state. Set `AK_PYTHON` to an interpreter executable if automatic discovery selects the wrong Python; its value must contain no arguments or surrounding quotes. `--check-runtime` belongs to the Node launchers, not the pip-installed Python entry points.

## Work across devices

1. Create a GitHub Issue with requirements, acceptance criteria, an accountable person, and an explicit worker/device assignment.
2. On the assigned device, read the Issue, related work, committed instructions, and the selected knowledge revision. Inspect the implementation before trusting capability claims.
3. Perform authorized development with your chosen tools. Deliver code through a branch and linked PR; record source revisions and validation results in progress updates.
4. On handoff, name the next executor and reconcile unfinished work. The next device reads GitHub and the same pinned knowledge instead of copying a live database or agent session.

Use the [GitHub-first workflow](docs/github-first.md) for the full process. GitHub assignees identify accountable people; worker/device names and progress comments do not provide a distributed lease.

### Queue progress during an outage

`ak-sync` reads exported v1 execution-receipt files from the external local plugin, or queues authorized in-flight progress intents. Keep receipt files and the JSON queue private:

```powershell
ak-sync --repo OWNER/REPO --sync-dir .local/sync ingest --handoff-dir .local/handoff
ak-sync --repo OWNER/REPO --sync-dir .local/sync --allow-writes run
ak-sync --repo OWNER/REPO --sync-dir .local/sync status
```

`run` performs one synchronization pass; invoke it again when reconnecting. It reads remote state to reconcile uncertain writes and reports permission failures, changed requirements, and unresolved ambiguity. Uncertain local execution requires human reconciliation in the execution component. See [synchronization policies](docs/sync-coordinator.md) for backoff, repost authorization, and operator resolution.

### Share knowledge and review overlap

Maintain reviewed Markdown on a configured knowledge branch, conventionally `team-knowledge-vault`, with `Context-Index.md` linking its topic documents. Retrieval records the commit and document digests. Knowledge proposals can be queued and checked against the branch tip for human review; publication remains an explicit GitHub/Git workflow. See [knowledge sharing](docs/knowledge-branch.md).

The optional `ak-overlap` reviewer calls DeepSeek through HTTPS and produces commit-bound reports with source-line evidence. GitHub Actions supports manual runs, Issue preflight through the `ready` label, and PR review through `overlap-review`. Configure `DEEPSEEK_API_KEY` separately from GitHub credentials. Model calls consume provider quota, and their findings remain advisory. See [review usage](docs/overlap-review.md) and [Actions configuration](docs/github-actions.md).

## Architecture and technology

```mermaid
flowchart LR
    A[Device A: developer or MCP host] --> C[ak-github: stdio MCP / CLI]
    B[Device B: developer or MCP host] --> D[ak-github: stdio MCP / CLI]
    C --> G[GitHub: Issues, PRs, knowledge branch]
    D --> G
    E[External local execution plugin] --> F[Exported receipt files]
    F --> S[ak-sync: private JSON queue]
    S --> C
    W[GitHub Actions / ak-overlap] --> R[DeepSeek snapshot review]
    R --> P[Validated advisory report]
    P --> G
```

- **GitHub Issues, PRs, and Markdown** give collaborators a shared task history, delivery workflow, and reviewable knowledge without an always-on developer workstation.
- **Python standard-library HTTPS and stdio MCP** keep collaboration installs small. The collaboration package reads GitHub directly and does not import local agent runners, start subprocesses, or initialize SQLite.
- **Commit references and SHA-256 digests** identify the context used by a task or review. They establish revision identity, not knowledge correctness or approval.
- **A separate JSON queue** keeps delayed synchronization apart from execution. The queue uses atomic file replacement and assumes a single operator; it does not provide distributed transactions or exactly-once delivery.
- **Separate review and publication steps** keep model analysis advisory and validate report targets and revisions before posting feedback.

### Repository structure

| Location | Responsibility |
| --- | --- |
| `packages/github-collaboration/` | `ak-github` API client, MCP tools, context and knowledge retrieval. |
| `packages/sync-coordinator/` | `ak-sync` receipt ingestion, queue, reconciliation, and proposal checks. |
| `packages/shared-contracts/` | v1 schemas, validators, digests, errors, and stdio MCP framing. |
| `agent_knowledge/` | Overlap review, Actions helpers, and retained `ak` / deprecated `ak github` compatibility entry points. |
| `bin/` | npm launchers and Python runtime discovery. |
| `.github/`, `tests/`, `examples/`, `docs/` | Workflows, verification, request examples, and usage/design records. |

The external local-execution repository owns `ak-local`, scheduling, mailboxes, GUI reconciliation, and the former local knowledge/HTTPS host. Historical two-plugin design and acceptance documents describe the earlier combined repository; use this README and the [capability index](docs/capabilities.md) for current ownership and entry points.

## Validation and current limits

Run the maintained regression and packaging checks in a virtual environment:

```powershell
python -m pip install -e ".[test]"
python -m pytest -q
npm test
npm run test:package
```

The test extra supplies pytest, PyYAML, and setuptools for isolated package checks. The secret-free GitHub-first workflow runs regression and packaging checks on Linux and Windows; model review has separate configuration and triggers.

Tests cover process-call isolation, API fixtures, knowledge digests, and injected outage/reconciliation cases. Live checks have exercised one-account GitHub reads, progress writes, and same-workstation independent-client knowledge retrieval. Physical two-device and independent-account end-to-end acceptance remains tracked in [Issue #14](https://github.com/ZS912719/github-agent-collab/issues/14).

Identical progress content with a new operation ID is rejected without a GitHub write and returns a terminal `rejected_duplicate` synchronization receipt; it is not retried automatically ([Issue #18](https://github.com/ZS912719/github-agent-collab/issues/18)). Existing receipt consumers must recognize this additional status. Known repair tasks cover [CI error diagnostics](https://github.com/ZS912719/github-agent-collab/issues/19) and [nested knowledge indexes](https://github.com/ZS912719/github-agent-collab/issues/20). A passing fixture suite alone does not establish a complete live deployment.
