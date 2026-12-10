# Optional CLI utilities and MCP compatibility

The [base workflow](github-first.md) needs only Skill + gh/Git. Install packages below only for a selected utility or an existing MCP client. Old commands, imports, schemas and data remain supported in this first simplification pass. No automatic migration or removal is performed.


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

