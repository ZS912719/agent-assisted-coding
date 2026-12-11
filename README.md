# GitHub Agent Collab

GitHub Agent Collab helps coding agents coordinate work in one repository through GitHub Issues, PRs and versioned Markdown. Its Skill uses gh/Git to report whole-project progress, explicitly confirm feature scope, establish and verify a task, then implement and leave evidence-backed handoffs. Optional `agent-collab` utilities provide checked knowledge, progress summaries, durable synchronization and advisory review. Legacy command entry points and MCP have been removed.

## Install and run the Skill

Base use requires **Git**, **GitHub CLI (gh)**, repository access and a coding agent that can run commands. It needs no Python, Node, MCP host, provider key or separate knowledge branch. Each device authenticates privately through gh.

Choose **prompt installation** or **command-line installation** below. Both install the complete Skill, including `references/`, into the target project's `.agents/skills/github-agent-collab` directory for Codex. Run installation from the root of the project you want to coordinate, not from this tool's source checkout. Neither method installs the optional Python CLI or starts a feature task.

### Option A: install with a prompt

Open the target project in Codex and send:

```text
Install the github-agent-collab Skill from
https://github.com/ZS912719/github-agent-collab (branch main).
Use project scope: .agents/skills/github-agent-collab in this repository.
Inspect the source and existing destination before writing. Copy the complete
skills/github-agent-collab folder, including SKILL.md and references/.
If the destination or another installed Skill with that name exists, stop and
ask how to handle it; do not overwrite or delete anything.
Record the exact source commit and show the installed files and how to invoke it.
Install only the Skill: no MCP, legacy commands, optional Python utilities or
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
    git clone --branch main --single-branch https://github.com/ZS912719/github-agent-collab.git $skillSource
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
    git clone --branch main --single-branch https://github.com/ZS912719/github-agent-collab.git "$skill_source"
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
First read remote state and report whole-repository progress with evidence.
Then ask me to confirm scope, exclusions, exceptions and acceptance, and wait.
After my answer, recheck related changes, create or confirm reuse of an Issue,
verify its content/assignee and any milestone I specified, and give me its link.
Only then implement within confirmed scope. Do not merge or publish a release.
```

See [phase commands](skills/github-agent-collab/references/commands.md), [workflow](docs/github-first.md) and [behavioral acceptance](skills/github-agent-collab/references/acceptance.md).

| Phase | Required outcome |
| --- | --- |
| Remote read | Local status/remotes/instructions; all Issue/PR metadata with complete pagination, including closed/merged work. Relevant requirements, blockers and handoff comments. |
| Project feedback | Open tasks/PRs/owners/milestones/evidenced blockers/unknowns; closed/merged summary, read time, coverage, missing information and links. |
| Scope gate | Explicit question after feedback; wait for confirmation. No task or feature-code writes before confirmation. |
| Task gate | Related-state recheck, confirmed creation/reuse, content/assignee/milestone read-back and link before coding. |
| Delivery | Source/knowledge commits, validation/limits, assumptions, PR and explicit handoff. |

Assignment does not mean work has started; PR submission does not mean delivery is complete; Issue closure need not mean acceptance. Default Issue assignee is current gh login on the target host. A milestone is used only when the developer specifies an existing one. Missing identity, ambiguous milestone, incomplete reads, partial metadata writes and uncertain creation pause implementation; preserve the same task and reconcile. Assignee is not agent execution identity or a distributed lock.

## Optional Python utilities

Only if you need the optional utilities, obtain a separate source checkout and install its root package in a private environment. Copying the Skill alone does not install this package:

```sh
git clone https://github.com/ZS912719/github-agent-collab.git
cd github-agent-collab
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

Python 3.12+ and setuptools>=68 for building are required; pip may need network access for build prerequisites. The aggregate package includes all three internal component libraries. Install it separately from component distributions whose module files overlap. Component wheels are internal libraries and expose no executable. Source-checkout Python module calls require an installed environment; there is no legacy import bootstrap.

`agent-collab` has focused `progress`, `knowledge`, `sync` and `review` commands. See [interfaces, authentication and data policy](docs/optional-tools.md). Base queries, Issue/PR creation and ordinary comments remain gh/Git operations. Optional REST utilities currently support github.com, use GH_TOKEN/GITHUB_TOKEN privately, and verify gh/token identity and repository before remote writes. They do not inherit gh login automatically. Model review needs separately authorized provider use.

**Breaking change:** `ak`, `ak github`, `ak-github`, `ak-sync`, `ak-overlap`, generic `methods`/`call`, MCP servers and old import aliases are removed. No replacement aliases or client configuration migration are supplied. Existing global installations are not uninstalled; select a fresh environment. Queues, receipts, comments and knowledge data are preserved; recognized v1 data is read without automatic conversion and backed up before utility writes. Unknown/corrupt state stops processing.

The npm archive now contains only Skill, references and documentation/examples, with no executable or Python runtime. `npm pack` is an optional distribution convenience, not a base dependency. Existing [v0.1.0 release assets](https://github.com/ZS912719/github-agent-collab/releases/tag/v0.1.0) predate these changes and are unchanged. Use a current source checkout until a later release is authorized. These instructions do not publish a release or registry package.

## Architecture and technology

```mermaid
flowchart LR
    A[Coding agent + Skill] --> B[gh / Git]
    B --> G[One GitHub repository: Issues / PRs / Markdown]
    A -. selected utility .-> C[agent-collab Python CLI]
    C --> P[Progress / knowledge / sync / review services]
    P --> G
    P --> Q[Private v1 queue / receipts / backups]
    P -. authorized review .-> R[Provider API: advisory report]
```

- **Skill + gh/Git** makes the collaboration sequence explicit without duplicating ordinary GitHub queries.
- **Reviewed Markdown and fixed commits** retain durable decisions and content identity; they do not prove semantic agreement or approval.
- **Python standard-library services** retain tested validation, own-author publication and uncertain-write recovery without a protocol server.
- **Private atomic JSON state** separates delayed publication from execution, with a single-operator queue and no exactly-once guarantee.
- **Separate review/publication steps** preserve advisory evidence and stale-target checks; model tools are internal function calls, not MCP.

| Location | Responsibility |
| --- | --- |
| `skills/github-agent-collab/` | Single-repository workflow, phase commands and acceptance criteria. |
| `agent_knowledge/commands.py` | Sole public CLI: agent-collab. |
| `packages/github-collaboration/` | Internal REST, progress and checked knowledge logic. |
| `packages/sync-coordinator/` | v1 queue, backup, reconciliation and proposal validation. |
| `packages/shared-contracts/` | Preserved data validators, digests and errors. |
| `agent_knowledge/` | Review/report validation and trusted internal CI orchestration. |
| `tests/agent_scenarios/` | Isolated simulated GitHub and actual Codex scenario runner. |

Local execution/mailboxes/scheduling remain in [stop-being-a-humain-api](https://github.com/ZS912719/stop-being-a-humain-api). No changes to that repository or its data are implied. [Decision 0003](docs/decisions/0003-skill-first-collaboration.md) records the current boundary; older two-plugin records are historical.

## Verification and limits

```sh
python -m pip install -e ".[test]"
python -m pytest -q
npm run test:package
```

Offline regressions exercise retained algorithms, absence of old interfaces, clean Python installation and Skill-only archive contents. Actual Codex behavioral runs are separately authorized and recorded through the [acceptance specification](skills/github-agent-collab/references/acceptance.md); CI does not start models. Mock commands, actual agent decisions and unrun live/account/device observations must be reported separately. Installing the CLI does not enforce Skill compliance.

The maintained [collaboration lifecycle and evidence map](docs/collaboration-lifecycle.md) follows an explicitly hypothetical feature from project feedback through confirmation, implementation, recovery, handoff and developer-controlled delivery. Each stage and failure branch identifies its responsible actor, checked implementation revision, evidence environment and verified/simulated/unverified limits.

[Issue #14](https://github.com/ZS912719/github-agent-collab/issues/14) is closed as not planned, not accepted; a replacement real-device task awaits separate creation. [Issue #20](https://github.com/ZS912719/github-agent-collab/issues/20), nested knowledge-index links, stays separate. Existing overlap workflow startup failures remain disclosed independently; no paid review run is part of verification.
