# GitHub Agent Collab

GitHub Agent Collab is a GitHub collaboration MCP plugin for developers and AI agents working across devices. Use it to retrieve shared tasks, read the same versioned project knowledge, publish task progress, and check proposed work for overlap with existing code. The companion `ak-sync` CLI queues progress and execution receipts during GitHub outages and reconciles uncertain writes when connectivity returns. These tools reduce repeated context setup, duplicated implementation, and lost handoff information between sessions.

Local agent execution, mailboxes, and scheduling live in the separate [stop-being-a-humain-api](https://github.com/ZS912719/stop-being-a-humain-api) project. You can use this repository's collaboration plugin on its own.

The repository name is `github-agent-collab`. Python distribution names, imports, and the `ak-github` / `ak-sync` commands retain their existing names.

Release `v0.1.0` uses package version `0.1.0` across the Python distributions and npm archive. Download packages from [GitHub Releases](https://github.com/ZS912719/github-agent-collab/releases). Contract schema version `1.0` and the MCP protocol version are independent of the package version.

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

### Dependencies and installation choices

Choose **Python installation** for a dedicated virtual environment, or **npm launchers** to run bundled Python sources without pip installation. Both provide the same collaboration plugin. The optional `ak-sync` CLI queues and reconciles progress; it is not a second MCP server.

| Dependency | Required for | Notes |
| --- | --- | --- |
| Python 3.12+ | Both installation choices | Must be available to the MCP host, not only an interactive terminal. |
| pip and `venv` | Python installation | Some Linux distributions supply these as separate OS packages. |
| Git | Cloning/updating a source checkout | Collaboration API operations do not launch Git. A transferred npm archive needs no checkout. |
| `setuptools>=68` | Building the Python packages | pip normally downloads it into an isolated build environment. Offline installation needs it prepared separately. |
| Node.js 22+ and npm | npm launchers only | Python is still required; Node does not replace it. |
| A stdio MCP host | Agent integration | CLI use works without an MCP host. Configuration syntax depends on the client. |
| GitHub credential and HTTPS access to `api.github.com` | Live task/context/knowledge operations | Configure `GH_TOKEN` or `GITHUB_TOKEN` privately on each device. Local schema discovery works without network access. |
| DeepSeek API key | Optional overlap review only | Not required for installation, MCP discovery, or GitHub collaboration. |

The collaboration runtime uses the Python standard library plus the bundled `agent-knowledge-contracts` package. Synchronization additionally depends on `agent-knowledge-github`. Neither requires a database, scheduler, local execution plugin, or a model-provider SDK. GitHub CLI (`gh`) is optional for manual GitHub operations; `gh auth login` alone does not populate the server's token environment.

### Option A: Python installation

Start from a new checkout, or reuse an existing checkout after inspecting its changes and selected revision. The following commands clone the default branch. For repeatable installation across devices, agree on a commit and check out that same commit before installing.

```sh
git clone https://github.com/ZS912719/github-agent-collab.git
cd github-agent-collab
git rev-parse HEAD
```

Create an isolated environment and install the collaboration packages. Activation is unnecessary when calling the environment's interpreter directly.

Windows PowerShell (if Python is registered only with the Windows launcher, use `py -3.12` instead of `python` when creating the environment):

```powershell
python --version
python -m venv .venv
.venv\Scripts\python.exe -m pip install ./packages/shared-contracts ./packages/github-collaboration
.venv\Scripts\python.exe -m agent_knowledge_github --repo OWNER/REPO methods
```

macOS / Linux:

```sh
python3 --version
python3 -m venv .venv
.venv/bin/python -m pip install ./packages/shared-contracts ./packages/github-collaboration
.venv/bin/python -m agent_knowledge_github --repo OWNER/REPO methods
```

Replace `OWNER/REPO` with the repository you want to collaborate on; it need not be this plugin's own repository. `methods` should return seven tool schemas without contacting GitHub. These commands install the checked-out packages, not similarly named public PyPI packages. Normal pip builds may need package-index access for build dependencies.

To add the **optional synchronization CLI**, use the same interpreter:

```powershell
.venv\Scripts\python.exe -m pip install ./packages/shared-contracts ./packages/github-collaboration ./packages/sync-coordinator
.venv\Scripts\python.exe -m agent_knowledge_sync --repo OWNER/REPO --sync-dir .local/sync status
```

On macOS/Linux, substitute `.venv/bin/python`. Keep each device's sync directory private and independent. If the environment's scripts directory is on `PATH`, the equivalent entry points are `ak-github` and `ak-sync`.

To install from the release instead of a checkout, download the `agent_knowledge_contracts` and `agent_knowledge_github` wheels into one directory, plus `agent_knowledge_sync` if needed. Verify them against `SHA256SUMS.txt`, create the environment above, and run from the download directory:

```powershell
.venv\Scripts\python.exe -m pip install --no-index --find-links . agent-knowledge-contracts==0.1.0 agent-knowledge-github==0.1.0
.venv\Scripts\python.exe -m pip install --no-index --find-links . agent-knowledge-sync==0.1.0
```

The second command is optional. On macOS/Linux, substitute `.venv/bin/python`. Wheel installation needs neither Git nor a build backend. The aggregate `agent_knowledge` wheel is an alternative containing all three components and the legacy/overlap commands; install it in a separate environment rather than alongside the component distributions, which contain overlapping module files. Source archives require build dependencies. Keep the external local execution plugin in its own environment because its shared-contract dependency version can differ.

For **optional overlap review and development checks**, install the aggregate root package into that environment:

```powershell
.venv\Scripts\python.exe -m pip install -e ".[test]"
.venv\Scripts\ak-overlap.exe --help
```

On macOS/Linux, use `.venv/bin/python` and `.venv/bin/ak-overlap`. The test extra installs pytest, PyYAML, and setuptools. An actual overlap review also needs Git, `DEEPSEEK_API_KEY`, and a concrete task or PR target; see the [review guide](docs/overlap-review.md) and [Actions setup](docs/github-actions.md).

### Authentication and MCP connection

Configure `GH_TOKEN` or `GITHUB_TOKEN` privately in the environment that launches the MCP host, then restart/reload the host if it was already running. A variable set in a terminal is not automatically inherited by an already-open desktop client. Each device supplies its own credentials. Repository access needs Contents read, Issues read, and Pull requests read; progress publishing also needs Issues write. Keep credentials and device-specific host configuration private. Never paste a token into an installation prompt, commit it, or put it in command arguments.

Configure your stdio MCP host with these command and argument values, adapting the surrounding configuration format to your host:

```json
{
  "command": "python",
  "args": ["-m", "agent_knowledge_github", "--repo", "OWNER/REPO", "mcp"]
}
```

This JSON shows the server's command and arguments, not a universal client configuration file. In your host's supported local server configuration, name the server `github-team` and select the virtual environment's actual Python executable as `command`; do not rely on its working directory or terminal activation. Keep machine-specific interpreter paths in private client settings. Preserve existing servers and unrelated settings.

Enable progress publishing by inserting `--allow-writes` before `mcp` only after authorizing writes; discovery then exposes eight tools. On Windows, use the Python executable rather than a `.cmd` shim. Reload the server and verify the host discovers all seven read tools. A manually launched `mcp` process waits for protocol messages on stdin; that alone does not establish a successful host connection.

For CLI calls, edit the example JSON files for your repository and task. These short commands assume the environment's scripts directory is on `PATH`; otherwise use the interpreter form from Option A with the same arguments:

```powershell
ak-github --repo OWNER/REPO call list_tasks --input examples/github-list.json
ak-github --repo OWNER/REPO call get_task --input examples/github-task.json
ak-github --repo OWNER/REPO call get_context --input examples/github-context.json
ak-github --repo OWNER/REPO call get_knowledge_reference --input examples/github-knowledge-ref.json
ak-github --repo OWNER/REPO --allow-writes call report_progress --input examples/github-progress.json
```

### Option B: npm launchers

Node.js 22+, npm, and Python 3.12+ are required. From the checkout obtained above, run the bundled sources directly; no `npm install` or pip installation is needed for these commands:

```powershell
node bin/ak-github.cjs --check-runtime
node bin/ak-github.cjs --repo OWNER/REPO methods
node bin/ak-github.cjs --repo OWNER/REPO mcp
node bin/ak-sync.cjs --repo OWNER/REPO status
```

To distribute the checked-out version to another device:

```powershell
npm pack
npm install --global ./agent-knowledge-0.1.0.tgz
ak-github --check-runtime
ak-sync --check-runtime
```

Transfer the generated archive to the receiving device and run the global installation command there, or install it on the producing device. The archive name above corresponds to version `0.1.0`; use the actual filename printed by `npm pack`. Inspect `npm prefix --global` if the installed commands are missing from `PATH`.

The package is private and is not published to the npm registry: do not substitute `npm install -g agent-knowledge`. It contains source rather than a Python runtime, credentials, or team state. Set `AK_PYTHON` to an interpreter executable if automatic discovery selects the wrong Python; its value must contain no arguments or surrounding quotes. `--check-runtime` belongs to the Node launchers, not the pip-installed Python entry points.

For MCP integration with this choice, use the actual `node` executable as the command and pass the actual `bin/ak-github.cjs` location followed by `--repo`, `OWNER/REPO`, and `mcp` as separate arguments. The script must stay at its location inside the checkout or installed package. The Python-module MCP configuration above applies to Option A.

### Install with an agent prompt

Paste this into your chosen coding/MCP client. Replace `OWNER/REPO` and specify the client you want configured. The agent still needs filesystem access and permission to install packages; the prompt does not install missing system software or grant GitHub access by itself.

```text
Install the GitHub Agent Collab collaboration MCP plugin from:
https://github.com/ZS912719/github-agent-collab
Target repository: OWNER/REPO
Target MCP client: <client name>
Install the collaboration plugin only; add ak-sync only if I request it.

Read README.md, AGENTS.md, and docs/prompts/github-onboarding.md first.
Reuse a suitable existing checkout after inspecting git status and remote changes;
otherwise clone the repository. Record the selected commit. Preserve user changes.
Verify Python 3.12+, pip/venv, Git for checkout, and the client's stdio MCP support.
Use a project-local virtual environment and install the checked-out shared-contracts
and github-collaboration packages. Do not substitute public packages with similar names.

Before editing client settings, inspect the client's supported configuration format.
Add a private local server named github-team using the environment's actual Python
executable and arguments: -m agent_knowledge_github --repo OWNER/REPO mcp.
Keep existing servers, permissions, model settings and unrelated configuration intact.
Do not enable --allow-writes, install the local execution plugin, publish knowledge,
start development, or call another model as part of this installation.

Check only whether GH_TOKEN or GITHUB_TOKEN is available to the server process.
Never display or copy a token or ask me to paste it into chat. If missing, explain
the required read permissions and private configuration, then stop live checks.
If dependencies, network access, configuration support or permissions are missing,
report the exact blocker; do not silently change system settings or claim success.

Run offline methods discovery and expect seven read tools. Reload the MCP connection
and verify tools through the client. If a reload cannot be performed, give its exact
steps and mark connection verification pending. With credentials and connectivity,
run list_tasks and related_work as read-only checks against the target repository.
Report versions, interpreter, source commit, discovered tools, checks and blockers.
Do not claim physical two-device acceptance from installation or discovery alone.
```

The [full onboarding prompt](docs/prompts/github-onboarding.md) includes additional context and verification steps for this project's own repository. Adapt its target repository before using it elsewhere. For local execution and mailboxes, follow the separate [local execution plugin installation guide](https://github.com/ZS912719/stop-being-a-humain-api#readme).

### Installation troubleshooting

| Symptom | Action |
| --- | --- |
| Python is missing or older than 3.12 | Install a supported interpreter, then recreate the environment with it. For npm launchers, check `AK_PYTHON`. |
| `venv` or pip is unavailable | Install the matching OS Python components, then repeat environment creation. No activation-policy change is needed for the direct interpreter commands above. |
| pip cannot download the build backend | Restore package-index connectivity or prepare compatible local wheels and `setuptools>=68` in advance. The standard pip instructions above are not an offline bootstrap. |
| `No module named agent_knowledge_github` | Use the interpreter where both checked-out packages were installed; compare it with the MCP command. |
| CLI discovery works, but the client shows no tools | Check the client's config format, executable path, reload state and server stderr. CLI discovery alone does not test the host connection. |
| GitHub returns authentication/access errors | Check the server process's token presence, target repository access and read/write permissions privately. Do not dump the environment. |
| DNS, timeout, or rate-limit failure | Report the read check as blocked and retry after connectivity or quota recovers. Never treat missing data as a successful empty result or blindly retry an uncertain write. |

Successful installation establishes local startup and the checks actually performed. Two-device/account behavior, local execution, and outage reconciliation require their own [Issue #14 acceptance run](https://github.com/ZS912719/github-agent-collab/issues/14).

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
