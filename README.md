# Agent Assisted Coding

Agent Assisted Coding is a single-repository collaboration toolkit for coding agents and developers. Its `github-agent-collab` Skill guides agents through task progress reporting, scope confirmation, GitHub Issue verification, implementation and evidence-backed handoffs using GitHub CLI and Git. Optional Python tools publish progress summaries, validate versioned knowledge references, reconcile queued updates and generate advisory reviews.

## Release packages

Download the packages and `SHA256SUMS.txt` from [v1.0.0](https://github.com/ZS912719/agent-assisted-coding/releases/tag/v1.0.0):

- **Skill ZIP**: extract `github-agent-collab/` into the target project's `.agents/skills/` directory, preserving `references/`. Stop if that Skill already exists.
- **npm TGZ**: contains the Skill and documentation; no executable or Python runtime.
- **Python wheel**: install the optional utilities in a Python 3.12+ virtual environment with `python -m pip install ./agent_knowledge-1.0.0-py3-none-any.whl`.
- **Python source archive**: build or install the same utilities from source; setuptools>=68 is required.

The Python wheel includes all internal libraries. Choose it for `agent-collab`; choose the Skill ZIP for the agent workflow. The installation instructions below also support copying the Skill from source.

## Install and run the Skill

Base use requires **Git**, **GitHub CLI (gh)**, repository access and a coding agent that can run commands. It needs no Python, Node, MCP host, provider key or separate knowledge branch. Each device authenticates privately through gh.

Choose **prompt installation** or **command-line installation** below. Both install the complete Skill, including `references/`, into the target project's `.agents/skills/github-agent-collab` directory for Codex. Run installation from the root of the project you want to coordinate, not from this tool's source checkout. Neither method installs the optional Python CLI or starts a feature task.

### Option A: install with a prompt

Open the target project in Codex and send:

```text
Install the github-agent-collab Skill from
https://github.com/ZS912719/agent-assisted-coding (branch main).
Use project scope: .agents/skills/github-agent-collab in this repository.
Inspect the source and existing destination before writing. Copy the complete
skills/github-agent-collab folder, including SKILL.md and references/.
If the destination or another installed Skill with that name exists, stop and
ask how to handle it; do not overwrite or delete anything.
Record the exact source commit and show the installed files and how to invoke it.
Install only the Skill: no optional Python utilities or
client configuration changes. Do not start implementation or write GitHub tasks.
```

The agent needs access to the source repository and permission to write the selected project directory. A failed download or copy is an incomplete installation; inspect any partial destination before retrying. This prompt describes requested behavior, not a guarantee of agent compliance.

### Option B: install from the command line

From your target project's root, use one of these blocks. The source is cloned into a newly created temporary directory; the printed commit identifies the installed revision. `main` changes over time: inspect that checkout before copying, or check out a reviewed commit there first. Stop if a same-named Skill is already available in another scope; the commands guard the destination directory only.

Windows PowerShell:

```powershell
& {
    $ErrorActionPreference = 'Stop'
    $skillDestination = '.agents/skills/github-agent-collab'
    if (Test-Path -LiteralPath $skillDestination) { throw 'Skill already exists; inspect it before updating.' }
    $skillSource = Join-Path ([IO.Path]::GetTempPath()) ('github-agent-collab-' + [guid]::NewGuid())
    git clone --branch main --single-branch https://github.com/ZS912719/agent-assisted-coding.git $skillSource
    if ($LASTEXITCODE -ne 0) { throw 'Source download failed; installation stopped.' }
    git -C $skillSource rev-parse HEAD
    if ($LASTEXITCODE -ne 0) { throw 'Source revision lookup failed.' }
    # Inspect the cloned Skill before continuing with the copy.
    New-Item -ItemType Directory -Path '.agents/skills' -Force | Out-Null
    New-Item -ItemType Directory -Path $skillDestination | Out-Null
    Copy-Item -Path (Join-Path $skillSource 'skills/github-agent-collab/*') -Destination $skillDestination -Recurse
    Get-ChildItem -LiteralPath $skillDestination -Recurse
}
```

POSIX shell (Linux/macOS):

```sh
(
    set -eu
    skill_destination='.agents/skills/github-agent-collab'
    if [ -e "$skill_destination" ] || [ -L "$skill_destination" ]; then
        echo 'Skill already exists; inspect it before updating.' >&2
        exit 1
    fi
    skill_source=$(mktemp -d)
    git clone --branch main --single-branch https://github.com/ZS912719/agent-assisted-coding.git "$skill_source"
    git -C "$skill_source" rev-parse HEAD
    # Inspect the cloned Skill before continuing with the copy.
    mkdir -p '.agents/skills'
    mkdir "$skill_destination"
    cp -R "$skill_source/skills/github-agent-collab/." "$skill_destination/"
    find "$skill_destination" -type f -print
)
```

These blocks do not overwrite an existing destination or remove the temporary checkout. Keep its path and printed revision for review; remove it manually when no longer needed. If copying fails, preserve and inspect the partial destination instead of blindly rerunning. The full command blocks perform the copy when pasted; split them at the inspection comment if you want to review the source first. Neither block configures gh authentication or modifies remote tasks.

### Verify and invoke

Confirm `SKILL.md`, `references/commands.md` and `references/acceptance.md` are present. According to the [Codex Skill guide](https://learn.chatgpt.com/docs/build-skills), Codex discovers project Skills under `.agents/skills`; changes are detected automatically, and restarting Codex can help if the Skill is missing. In Codex CLI/IDE, select it with `/skills` or mention `$github-agent-collab`. Discovery and invocation differ across clients; installation alone does not enforce this workflow.

For other coding agents, copy the **whole** [Skill folder](skills/github-agent-collab/SKILL.md) into that client's documented skill directory, preserving relative references and stopping on conflicts. If local Skill discovery is unsupported, ask the agent to read `SKILL.md` and its linked references explicitly from a source checkout. Client-specific discovery outside Codex is not verified here.

Authenticate gh on the intended host before running a task:

```sh
gh auth login --hostname github.com
gh auth status --hostname github.com
```

Use your actual host for enterprise repositories. The Skill supports one explicitly selected target repository; multi-repository aggregation is outside this version. Record the Skill revision separately from source/knowledge commits. Installing the Skill does not install Git/gh, authorize remote task writes or begin feature implementation. For a first task, explicitly invoke the Skill and supply your goal:

```text
Use $github-agent-collab (or read the installed SKILL.md and references explicitly).
Target host/repository: github.com / OWNER/REPO
I want to implement: <feature goal>
First read remote state and report task-specific progress with evidence.
Explain the affected business flow, data flow, transaction boundaries and module responsibilities with source references. Add a Mermaid diagram for complex flows.
Then ask me to confirm scope, exclusions, exceptions and acceptance, and wait.
After my answer, recheck related changes, create or confirm reuse of an Issue,
verify its content/assignee and any milestone I specified, and give me its link.
Only then implement within confirmed scope. Do not merge or publish a release.
```

See [phase commands](skills/github-agent-collab/references/commands.md), [workflow](docs/github-first.md) and [behavioral acceptance](skills/github-agent-collab/references/acceptance.md).

| Phase | Required outcome |
| --- | --- |
| Remote read | Local status/remotes/instructions; branch comparison and paginated searches by behavior and affected paths across open and historical Issues/PRs. Relevant requirements, blockers and handoff comments. |
| Task feedback | Relevant open tasks/PRs/owners/milestones/evidenced blockers/unknowns; closed/merged summary, read time, coverage, missing information and links. |
| Scope gate | Explicit question after feedback; wait for confirmation. No task or feature-code writes before confirmation. |
| Task gate | Related-state recheck, confirmed creation/reuse, content/assignee/milestone read-back and link before coding. |
| Delivery | Source/knowledge commits, validation/limits, assumptions, PR and explicit handoff. |

Assignment does not mean work has started; PR submission does not mean delivery is complete; Issue closure need not mean acceptance. Default Issue assignee is current gh login on the target host. A milestone is used only when the developer specifies an existing one. Missing identity, ambiguous milestone, incomplete reads, partial metadata writes and uncertain creation pause implementation; preserve the same task and reconcile. Assignee is not agent execution identity or a distributed lock.

## Optional Python utilities

Only if you need the optional utilities, obtain a separate source checkout and install its root package in a private environment. Copying the Skill alone does not install this package:

```sh
git clone https://github.com/ZS912719/agent-assisted-coding.git
cd agent-assisted-coding
python -m venv .venv
```

Windows PowerShell:

```powershell
.venv/Scripts/python.exe -m pip install .
.venv/Scripts/agent-collab.exe --help
```

POSIX:

```sh
.venv/bin/python -m pip install .
.venv/bin/agent-collab --help
```

Python 3.12+ and setuptools>=68 for building are required; pip may need network access for build prerequisites. The root package includes all three internal component libraries and exposes the `agent-collab` executable. Install the root package in its own virtual environment.

`agent-collab` has focused `progress`, `knowledge`, `sync` and `review` commands. See [interfaces, authentication and data policy](docs/optional-tools.md). Base queries, Issue/PR creation and ordinary comments remain gh/Git operations. Optional REST utilities currently support github.com, use GH_TOKEN/GITHUB_TOKEN privately, and verify gh/token identity and repository before remote writes. They do not inherit gh login automatically. Model review needs separately authorized provider use.

### Utility usage

Run global options before the command:

```sh
agent-collab --repo OWNER/REPO progress inspect --issue 123
agent-collab --repo OWNER/REPO knowledge check --input .local/knowledge-request.json
agent-collab --repo OWNER/REPO --sync-dir .local/sync sync status
agent-collab --repo OWNER/REPO --sync-dir .local/sync --allow-writes sync run
```

Progress publication requires `--allow-writes`. Sync and knowledge proposals require an explicit private `--sync-dir`. Keep queues, receipts, backups and credentials outside version control. Review runs require a subject, source revisions, provider configuration and an output destination; see [optional tool usage](docs/optional-tools.md) for commands, input formats and failure handling.

The npm archive distributes the Skill, references, documentation and examples. It has no executable or Python runtime.

## Architecture and technology

```mermaid
flowchart LR
    A[Coding agent + Skill] --> B[gh / Git]
    B --> G[One GitHub repository: Issues / PRs / Markdown]
    A -. selected utility .-> C[agent-collab Python CLI]
    C --> P[Progress / knowledge / sync / review services]
    P --> G
    P --> Q[Private queue / receipts / backups]
    P -. authorized review .-> R[Provider API: advisory report]
```

- **Skill + gh/Git** makes the collaboration sequence explicit without duplicating ordinary GitHub queries.
- **Reviewed Markdown and fixed commits** retain durable decisions and content identity; they do not prove semantic agreement or approval.
- **Python standard-library services** implement validation, own-author publication and uncertain-write recovery without runtime dependencies.
- **Private atomic JSON state** stores queued updates and receipts, with backups and reconciliation for uncertain writes. Queues support a single operator and do not guarantee exactly-once publication.
- **Separate review/publication steps** preserve advisory evidence and stale-target checks; model tools are internal function calls, not MCP.

| Location | Responsibility |
| --- | --- |
| `skills/github-agent-collab/` | Single-repository workflow, phase commands and acceptance criteria. |
| `agent_knowledge/commands.py` | Sole public CLI: agent-collab. |
| `packages/github-collaboration/` | Internal REST, progress and checked knowledge logic. |
| `packages/sync-coordinator/` | Queue, backup, reconciliation and proposal validation. |
| `packages/shared-contracts/` | Shared data validators, digests and errors. |
| `agent_knowledge/` | Review/report validation and trusted internal CI orchestration. |
| `tests/agent_scenarios/` | Isolated simulated GitHub and actual Codex scenario runner. |

## Validation and operating boundaries

From the source checkout:

```sh
python -m pip install -e ".[test]"
python -m pytest -q
npm run test:package
```

The Python suite checks CLI behavior, data validation, synchronization, review handling and isolated agent-scenario fixtures. The npm check packs the Skill archive, installs it offline and checks its contents and documentation links. Actual agent behavior uses the separate [behavioral acceptance specification](skills/github-agent-collab/references/acceptance.md).

The Skill guides an agent's workflow; installation does not enforce compliance, provide a distributed task lock or authorize merging and releases. Model reviews are advisory. Optional REST utilities support github.com; base gh/Git operations use the explicitly selected host. Task digests used by synchronization cover Issue number, title, body and state, so agents must inspect comments separately for requirement changes. Unknown or corrupt local state stops processing, and uncertain remote writes require reconciliation before retrying.
