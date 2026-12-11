# Single-repository Skill onboarding

Use this from a coding agent with gh/Git. It performs read-only setup; a later implementation request follows the complete Skill gate.

```text
Load skills/github-agent-collab/SKILL.md and its references from this checkout.
Target host/repository: <host> / OWNER/REPO (one repository only).
Inspect local state/remotes/instructions and compare remote revisions, preserving user changes.
Check gh authentication privately on the verified host; do not print credentials.
Read all repository Issue/PR metadata with complete pagination and relevant comments.
Report whole-project progress with time, coverage, unknowns, blockers and evidence links.
Do not create/update tasks, implement, configure a client, install optional utilities,
dispatch Actions, call another model, merge or publish during this read-only onboarding.
When later asked to implement, report progress first, explicitly ask goal/scope/exclusions/
exceptions/acceptance and wait for confirmation. Then recheck related changes, establish
or confirm reuse of a task, and verify content/current-gh assignee/any specified existing
milestone before providing the link and implementing. Partial/uncertain writes pause work.
Incomplete reads are not successful empty results. Assignment is not execution identity.
```
