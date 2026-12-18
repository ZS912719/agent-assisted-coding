# Agent Assisted Coding

Agent Assisted Coding helps developers use coding agents on a shared GitHub repository without losing track of what was decided, what is already in motion, and what still needs human judgment. Its [`github-agent-collab` Skill](skills/github-agent-collab/SKILL.md) helps an agent recover the context for a task, explain the current behavior, agree on the change with the developer, and leave a handoff that another person or agent can pick up.

## Why this Skill exists

A coding agent can produce a patch in one session while the reasoning behind it disappears into chat. The next session may reopen a settled question, duplicate an existing PR, or assume an assigned issue is being worked on. The cost shows up when someone has to reconstruct the decision, review the wrong change, or resume a task with an incomplete picture.

I see agent-assisted development as a collaboration in which people own the decisions and agents do more of the work needed to make those decisions well. The agent can find related work, trace how the system behaves today, and surface consequences the developer may have missed. The developer decides what outcome matters, what is in scope, and what evidence will be enough to accept the change. Once those decisions are clear, the agent can carry the work forward within that scope.

## What changes in practice

- **Start with the context that affects the task.** For a routine change, the agent looks for relevant issues, PRs, discussions, and repository history. It explains how the affected behavior works today and points to the evidence behind that explanation. This gives the developer a chance to correct an assumption before it becomes part of a patch.
- **Make the agreement visible.** The developer confirms the goal, scope, exceptions, and acceptance criteria. The GitHub issue carries that agreement, so someone joining later can understand the decision and follow the discussion.
- **Leave enough evidence to resume.** The handoff records what changed, what was checked, what remains uncertain, and what needs to happen next. An assignee tells you who is accountable. A PR gives you something to review. Acceptance is a separate decision.

GitHub is the shared record for this workflow. Issues capture agreements, PRs show changes and review history, and repository notes can preserve decisions that will matter on later tasks. That gives the next session a place to start even when the original chat is unavailable.

## Install the Skill

Use a coding agent with access to Git, GitHub CLI (`gh`), and the target repository. The Skill directory and invocation syntax depend on your client.

### Install with a prompt

Open the target repository in your coding agent and paste this prompt. If your client offers multiple installation scopes, specify one in the prompt or choose when the agent asks.

```text
Install the github-agent-collab Skill from
https://github.com/ZS912719/agent-assisted-coding (branch main).
Use this client's documented Skill directory for the current project, if
supported. Ask me to choose a scope if project installation is unavailable.
Copy the entire skills/github-agent-collab/ directory, including SKILL.md and
references/. If the Skill is already installed, show me the existing path
and ask before replacing it.
Verify that SKILL.md and both reference files are present, then report the
installed path, source commit, and how to invoke the Skill in this client.
Limit this task to installing the Skill. Leave GitHub issues and PRs alone.
```

### Install manually

Copy the complete [`skills/github-agent-collab/`](skills/github-agent-collab/) directory, including `references/`, into a Skill directory supported by your client. To install from a tagged version, download and extract the Skill ZIP from the [latest release](https://github.com/ZS912719/agent-assisted-coding/releases/latest), then copy the extracted `github-agent-collab/` directory. Inspect any existing installation before replacing it. If your client does not discover Skills, point the agent to `SKILL.md` and ask it to read the linked references from the same directory.

The GitHub release also provides an npm archive (`.tgz`) with the Skill and documentation, plus a Python wheel and source distribution for the [optional utilities](docs/optional-tools.md). Use `SHA256SUMS.txt` to verify downloaded files.

## Try the Skill

Check the active GitHub account with `gh auth status`. Invoke the Skill using your client's syntax, then give it a repository and a concrete goal.

> Use the github-agent-collab Skill in OWNER/REPO. We want users to be able to resume an interrupted import. Show me how imports work today and what related work already exists. Then ask me to confirm scope, failure cases, and acceptance before you change anything.

The Skill covers one GitHub repository at a time. See the [collaboration lifecycle](docs/collaboration-lifecycle.md) for a worked example, the [GitHub workflow](docs/github-first.md) for operating details, and the [optional utilities](docs/optional-tools.md) for progress reporting, versioned knowledge, synchronization, and advisory review. The basic Skill workflow uses Git and GitHub CLI.
