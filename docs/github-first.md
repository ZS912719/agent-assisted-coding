# GitHub-first collaboration

Use Issues for tasks, PRs for delivery, and [the capability index](capabilities.md) plus decision
records for durable context. [Decision 0001](decisions/0001-github-first.md) defines authority.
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
