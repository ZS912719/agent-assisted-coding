# Single-repository Skill onboarding

Use this from a coding agent with gh/Git. It performs read-only setup; a later implementation request follows the complete Skill gate.

```text
Load skills/github-agent-collab/SKILL.md and its references from this checkout.
Target host/repository: <host> / OWNER/REPO (one repository only).
Task focus (behavior / affected paths): <goal or paths to inspect>
Inspect local state/remotes/instructions and compare remote revisions, preserving user changes.
Check gh authentication privately on the verified host; do not print credentials.
Search by the requested behavior and affected paths across open and historical Issues/PRs. Follow all result pages and linked discussions. Pause dependent work on required lookup failures. Never claim repository-wide coverage.
Report task-specific progress with time, coverage, unknowns, blockers and evidence links.
Do not create/update tasks, implement, configure a client, install optional utilities,
dispatch Actions, call another model, merge or publish during this read-only onboarding.
When later asked to implement, report progress first, give a risk-scaled walkthrough of the
affected code plus material impact/compatibility/rollback risks, carry forward supplied
decisions, ask only unresolved boundaries (honoring any required confirmation gate) and wait
for confirmation. Then recheck related changes, establish or confirm reuse of a task, and
verify content/current-gh assignee/any specified existing milestone before providing the link
and implementing. At completion, explain before/after behavior (or the intended invariant),
distinguish observed evidence from expected outcomes, and disclose incomplete checks.
Partial/uncertain writes pause work. Incomplete reads are not successful empty results.
Assignment is not execution identity.
```
