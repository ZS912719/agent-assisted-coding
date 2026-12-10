# GitHub Agent Collab

GitHub Agent Collab helps coding agents share task requirements, implementation evidence and project decisions through GitHub Issues, PRs and versioned Markdown. Its default workflow is a reusable Skill using `gh` and Git, so a new session can inspect existing work, use the same recorded context and leave a useful handoff. Optional CLI utilities add checked knowledge retrieval, idempotent progress summaries, offline reconciliation and advisory overlap review; MCP remains an optional compatible interface.

Local agent execution, mailboxes and scheduling belong to the separate [stop-being-a-humain-api](https://github.com/ZS912719/stop-being-a-humain-api) project.

## Install the Skill

The base workflow requires **Git**, **GitHub CLI (`gh`)**, repository access and a coding agent that can run those commands. It needs no Python, Node.js, MCP host, model-provider key or separate knowledge branch. Authenticate privately with `gh auth login`; each device uses its own credentials.

```sh
git clone https://github.com/ZS912719/github-agent-collab.git
cd github-agent-collab
git rev-parse HEAD
gh auth status
```

Inspect the selected revision, then use [skills/github-agent-collab/SKILL.md](skills/github-agent-collab/SKILL.md). For clients with skill discovery, copy the **whole** `skills/github-agent-collab` folder into that client's supported skill directory. Skill discovery and reload locations vary by client; consult its instructions. Do not overwrite an existing skill without inspecting it. For an agent without skill discovery, explicitly ask it to read the Skill and its linked command reference. This repository does not edit client settings or install globally on your behalf.

The Skill supports other target repositories too: obtain this Skill once, then use it from the target source checkout with its own remote, instructions and Issue. Record the Skill revision separately from the task's source/knowledge commits.

## Run the workflow

```text
Use the github-agent-collab Skill from this checkout.
Target repository: OWNER/REPO
Task: Issue #NUMBER
First inspect remote changes, the full Issue/comment history and related Issues/PRs.
Read repository instructions and relevant Markdown at recorded commits.
Confirm task boundaries and one executor before implementation.
When publication is authorized, report commit/PR, checks, limitations and handoff.
Do not install optional packages, configure MCP or call another model for basic use.
```

Use the [onboarding prompt](docs/prompts/github-onboarding.md) for read-only setup and [command examples](skills/github-agent-collab/references/commands.md) for preflight and delivery. The [workflow guide](docs/github-first.md) explains authority, changing requirements and failure handling. A Skill guides behavior; it does not enforce execution or establish semantic consensus.

| Stage | Shared evidence |
| --- | --- |
| Before work | Issue and all comments, related work, confirmed scope/executor, source commit and selected knowledge commits/paths. |
| During work | Accepted requirement changes, meaningful progress, blockers and explicit handoff. |
| Delivery | Implementation commit, linked draft PR, validation results, unrun checks and assumptions. |
| Durable knowledge | Reviewed Markdown linked to sources and revisions, alongside code or on an existing knowledge branch. |

If remote checks fail, pause new implementation. Previously authorized work can continue within unchanged scope, recording the freshness gap. On an uncertain write, inspect the remote effect before retrying. Requirements in comments must be reviewed explicitly; the optional `task_digest` does not include them. GitHub assignees are accountable people, not distributed execution locks.

## Optional utilities and existing clients

| Need | Existing entry point | Additional prerequisites |
| --- | --- | --- |
| Own-author progress summary with duplicate detection | `ak-github --repo OWNER/REPO --allow-writes call report_progress --input FILE` | Python 3.12+, collaboration/contracts packages, private GitHub token. |
| Checked index and commit-pinned knowledge reads | `ak-github ... call get_knowledge_reference` / `read_knowledge_document` | Same read-only packages and token; configured existing knowledge branch. |
| Durable private queue and uncertain-write reconciliation | `ak-sync` | Sync package plus collaboration/contracts; one queue operator. |
| Advisory overlap review | `ak-overlap` or opt-in Actions | Aggregate Python package, Git, provider credentials and an authorized review target. |
| Retain an existing MCP client | `ak-github --repo OWNER/REPO mcp` | Same optional collaboration runtime and a configured stdio host. |

See [optional installation and usage](docs/optional-tools.md), [collaboration API](docs/github-collaboration.md), [sync policy](docs/sync-coordinator.md) and [overlap review](docs/overlap-review.md). Plain gh comments do not inherit CLI idempotency or durable retries. Model review is optional and advisory; it does not grant permission to merge.

Existing `ak`, deprecated `ak github`, `ak-github`, `ak-sync`, Python imports and MCP's seven read/eight opt-in tools remain compatible. No version, schema, queue, receipt, client configuration or knowledge data migration is included. Current released packages are [v0.1.0](https://github.com/ZS912719/github-agent-collab/releases/tag/v0.1.0); that historical release predates the Skill-first changes. Use this checkout for the Skill until a later release is explicitly published. Python/npm package identities remain unchanged; npm launchers still need Python.

## Architecture and technology

```mermaid
flowchart LR
    A[Coding agent + collaboration Skill] --> C[gh + Git]
    C --> G[GitHub Issues / PRs / versioned Markdown]
    A -. selected utility .-> U[Optional Python CLI]
    U --> G
    M[Existing MCP client] -. optional adapter .-> U
    S[ak-sync private queue] --> U
    R[Optional overlap CLI / Actions] --> E[Commit-bound advisory report]
    E --> G
```

- **Skill + gh/Git** keeps workflow decisions in readable instructions and uses existing tools for GitHub queries and committed files.
- **Issues, PRs and Markdown** provide shared requirements, delivery review and durable decisions without a central workstation.
- **Fixed commits** identify the context actually read. Optional SHA-256 manifests support exported/indexed document checks; neither establishes correctness or approval.
- **Optional Python standard-library utilities** retain deterministic validation, own-author publication and error handling. MCP is an adapter to those capabilities.
- **A private JSON queue** separates delayed publication from execution. It assumes one operator and does not provide distributed exactly-once delivery.

| Location | Responsibility |
| --- | --- |
| `skills/github-agent-collab/` | Portable Skill and gh/Git command reference. |
| `packages/github-collaboration/` | Optional API client, progress and knowledge utilities, compatible CLI/MCP. |
| `packages/sync-coordinator/` | Optional receipt queue, reconciliation and proposal checks. |
| `packages/shared-contracts/` | Retained v1 schemas, validators, digests and MCP framing. |
| `agent_knowledge/` | Overlap review, Actions helpers and legacy CLI compatibility. |
| `bin/` | Optional npm launchers and Python runtime discovery. |
| `.github/`, `tests/`, `examples/`, `docs/` | Workflows, verification, request examples and maintained/historical records. |

[Decision 0003](docs/decisions/0003-skill-first-collaboration.md) records this default and its compatibility boundary. Older two-plugin records remain historical; local execution is external. Use the [capability index](docs/capabilities.md) to locate current implementations.

## Development and verification

Only contributors running package tests need the development runtime:

```sh
python -m pip install -e ".[test]"
python -m pytest -q
npm test
npm run test:package
```

The test extra supplies pytest, PyYAML and setuptools. Secret-free CI checks supported Windows/Linux environments; model review has separate opt-in triggers. Tests cover fixture command flow, package links, compatible startup, knowledge validation and injected outage behavior. They do not prove agent compliance, semantic consensus or real physical two-device/account operation.

[Issue #14](https://github.com/ZS912719/github-agent-collab/issues/14) was closed **as not planned** by user direction during this scope change, not accepted. Real multi-device/account end-to-end evidence remains unrun; a replacement task awaits separate creation. [Issue #20](https://github.com/ZS912719/github-agent-collab/issues/20), nested knowledge-index link resolution, remains a separate open repair. Existing duplicate-progress rejection (#18) and knowledge-download failure handling (#21) are retained.
