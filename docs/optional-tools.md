# Optional CLI utilities and MCP compatibility

The [base workflow](github-first.md) needs only Skill + gh/Git. Install packages below only for a selected utility or an existing MCP client. Old commands, imports, schemas and data remain supported in this first simplification pass. No automatic migration or removal is performed.

## Select one capability

| Capability | Smallest source installation | Operational boundary |
| --- | --- | --- |
| Own-author summaries or checked knowledge | `shared-contracts` + `github-collaboration` | No MCP host or Node required. Explicit opt-in for writes. |
| Durable synchronization | Above + `sync-coordinator` | Private queue with one operator; optional external execution receipts, not an execution dependency. |
| Advisory overlap review | Aggregate root package in a separate environment | Includes the components plus overlap/CI; Git and separately authorized provider use. |
| Existing MCP client | Same packages as summaries/knowledge | Optional transport; retain current host settings until a separate change is requested. |

Do not install the aggregate distribution alongside component distributions: they own overlapping Python module files. Use the existing installation instructions below and select one environment. Base Skill users need none of these packages. Release v0.1.0 provides the historical utilities; it predates the Skill-first documentation.

## Invoke utilities without MCP

The following commands run from a source checkout after the selected installation. Use the environment's scripts directory on PATH, or replace `ak-github` with `python -m agent_knowledge_github` and `ak-sync` with `python -m agent_knowledge_sync`, using that environment's interpreter. Node is unnecessary for pip-installed commands. A read-only local schema check needs no token/network:

```sh
ak-github --repo OWNER/REPO methods
ak-sync --repo OWNER/REPO --sync-dir .local/sync status
```

For live API operations, privately supply `GH_TOKEN` or `GITHUB_TOKEN` to the process. `gh auth login` does not automatically supply this environment variable; do not print/export a token in a recorded command or commit it. The collaboration CLI retains its direct REST implementation; base use of gh does not replace that optional runtime's authentication or process-isolation contract.

### Progress publication

Copy [the progress example](../examples/github-progress.json) to a private JSON file and edit the Issue, status, worker/device, summary and HTTPS artifact links for the authorized task. Add an `operation_id` only when the caller can persist and reuse that operation identity accurately. After explicit publication authorization:

```sh
ak-github --repo OWNER/REPO --allow-writes call report_progress --input .local/progress.json
```

The implementation updates only the authenticated author's identifiable summary. Equal content is a no-op; equal content with a different explicit operation ID is terminal `rejected_duplicate`, with the actual remote operation ID returned. Multiple matching summaries are refused for reconciliation. A timeout is uncertain, not failure-with-no-effect: inspect the Issue before retrying, or use the persisted sync path. Direct `report_progress` is not a durable queue and does not provide sync's stale-revision preflight. See [the API contract](github-collaboration.md).

### Knowledge checking

Edit [the reference example](../examples/github-knowledge-ref.json) for the actual existing branch, root index and linked task. No implicit branch creation or publication occurs:

```sh
ak-github --repo OWNER/REPO call get_knowledge_reference --input .local/knowledge-reference-request.json
```

Read `availability_status` and `diagnostic_code`; branch, permission, rate-limit and offline failures are not empty successful knowledge. The call discards partial downloads. For a resolved reference, copy the returned full `knowledge_commit`, a document path and its digest into a request:

```json
{
  "knowledge_commit": "REPLACE_WITH_RETURNED_40_CHAR_COMMIT",
  "path": "topics/Workflow.md",
  "expected_sha256": "sha256:REPLACE_WITH_RETURNED_DOCUMENT_DIGEST"
}
```

```sh
ak-github --repo OWNER/REPO call read_knowledge_document --input .local/knowledge-document-request.json
```

These are integrity/index checks, not content approval. [Nested-index relative links (#20)](https://github.com/ZS912719/github-agent-collab/issues/20) remain a separate defect: this pass does not fix them or silently reinterpret failed lookups. The base Skill can read selected documents directly with `git show` at a fixed commit without an index or digest manifest. See [knowledge sharing](knowledge-branch.md).

### Durable queue and reconciliation

Use [the sync policy](sync-coordinator.md) for intent/receipt schemas and human resolution. Keep queues private; do not share one queue among concurrent operators or synchronize it through Git. With authorized progress and an existing receipt handoff (if using the external execution component):

```sh
ak-sync --repo OWNER/REPO --sync-dir .local/sync ingest --handoff-dir .local/handoff
ak-sync --repo OWNER/REPO --sync-dir .local/sync --allow-writes run
ak-sync --repo OWNER/REPO --sync-dir .local/sync status
```

`run` performs one pass, not a daemon. Uncertain writes are reconciled by remote reads, with bounded retries/backoff. Changed requirements/PR heads or conflicting newer results block publication. Auth failures stop retries; `rejected_duplicate` is terminal. Confirmed absence still requires explicit repost authorization by default. Uncertain execution is reconciled in the execution component and is never replayed by sync. Preserve old queues/receipts and existing approval gates.

### Optional model review

Install the aggregate package as below and follow [overlap review](overlap-review.md) or [Actions setup](github-actions.md). A concrete target, provider credentials and an authorized model run are required. No model run is a prerequisite for Skill onboarding, duplicate inspection or routine gh progress. Reports remain advisory and incomplete runs are not passing validation. Existing configured Actions triggers remain unchanged in this pass; do not add `ready`/`overlap-review` labels or dispatch a workflow as an onboarding side effect.


## Optional package installation

For optional CLI or MCP use, choose **Python installation** for a dedicated virtual environment, or **npm launchers** to run bundled Python sources without pip installation. Both provide the same collaboration plugin. The optional `ak-sync` CLI queues and reconciles progress; it is not a second MCP server.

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

On macOS/Linux, use `.venv/bin/python` and `.venv/bin/ak-overlap`. The test extra installs pytest, PyYAML, and setuptools. An actual overlap review also needs Git, `DEEPSEEK_API_KEY`, and a concrete task or PR target; see the [review guide](overlap-review.md) and [Actions setup](github-actions.md).

### Optional runtime authentication and MCP connection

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

### Optional MCP installation prompt

Paste this into your chosen coding/MCP client. Replace `OWNER/REPO` and specify the client you want configured. The agent still needs filesystem access and permission to install packages; the prompt does not install missing system software or grant GitHub access by itself.

```text
Install the GitHub Agent Collab collaboration MCP plugin from:
https://github.com/ZS912719/github-agent-collab
Target repository: OWNER/REPO
Target MCP client: <client name>
Install the collaboration plugin only; add ak-sync only if I request it.

Read README.md, AGENTS.md, and docs/prompts/github-mcp-onboarding.md first.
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

The [full onboarding prompt](prompts/github-mcp-onboarding.md) includes additional context and verification steps for this project's own repository. Adapt its target repository before using it elsewhere. For local execution and mailboxes, follow the separate [local execution plugin installation guide](https://github.com/ZS912719/stop-being-a-humain-api#readme).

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

Successful installation establishes only the checks actually performed. [Issue #14](https://github.com/ZS912719/github-agent-collab/issues/14) was closed as not planned by user direction, not accepted. Real physical two-device/account acceptance remains unrun and awaits a separately scoped future task.

