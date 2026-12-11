# GitHub Agent Collab

GitHub Agent Collab helps coding agents coordinate work in one repository through GitHub Issues, PRs and versioned Markdown. Its Skill uses gh/Git to report whole-project progress, explicitly confirm feature scope, establish and verify a task, then implement and leave evidence-backed handoffs. Optional `agent-collab` utilities provide checked knowledge, progress summaries, durable synchronization and advisory review. Legacy command entry points and MCP have been removed.

## Install and run the Skill

Base use requires **Git**, **GitHub CLI (gh)**, repository access and a coding agent that can run commands. It needs no Python, Node, MCP host, provider key or separate knowledge branch. Each device authenticates privately through gh.

```sh
git clone https://github.com/ZS912719/github-agent-collab.git
cd github-agent-collab
git rev-parse HEAD
gh auth status
```

Load [the Skill](skills/github-agent-collab/SKILL.md) and its linked references. For skill discovery, copy the **whole** `skills/github-agent-collab` folder into your client's supported skill directory after inspecting existing content; otherwise ask the agent to read the Skill explicitly. Client installation/reload differs by client. No global installation is performed by this repository.

The Skill supports one explicitly selected target repository; multi-repository aggregation is outside this version. Record the Skill revision separately from source/knowledge commits.

```text
Use the github-agent-collab Skill from this checkout.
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

Install the checked-out root package in a private environment:

```sh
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

The npm archive now contains only Skill, references and documentation/examples, with no executable or Python runtime. `npm pack` is an optional distribution convenience, not a base dependency. Existing [v0.1.0 release assets](https://github.com/ZS912719/github-agent-collab/releases/tag/v0.1.0) predate these changes and are unchanged. Use this checkout until a later release is authorized. No new release or registry publication is part of this PR.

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
