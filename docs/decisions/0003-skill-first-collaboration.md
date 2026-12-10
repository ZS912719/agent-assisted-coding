# Decision 0003: Skill-first workflow and focused CLI

Status: confirmed breaking revision in draft PR #30; no merge/release authorized. This supersedes the earlier staged proposal to retain old CLI/MCP compatibility.

The base workflow supports one explicitly selected repository through Skill + gh/Git: complete project metadata and evidenced feedback, explicit scope question/wait, related recheck, confirmed task creation/reuse, write verification/link, then implementation. Assignee defaults to current target-host gh login; milestone only when explicitly specified and existing. AC1–AC12 live in the Skill acceptance reference.

Expose one optional Python executable, agent-collab, with progress/knowledge/sync/review operations. Remove all old command names, generic method dispatch, compatibility aliases and MCP servers/framing/exports, including the independent report sink. Retain the report validator and provider function-call schema internally, migrate CI/sync/review callers and preserve their validation/error behavior.

Keep REST/environment-token auth for optional github.com services; write operations verify gh/token identity and repository rather than assuming them equal. Skill gh host identity and provider credentials remain separate. Existing v1 state/markers/digests are preserved, read without conversion, and backed up before mutations. Unknown/corrupt data stops; no automatic replay or permission expansion. Queue is single-operator, not exactly-once. Source/package refactoring grants no stable legacy Python API.

Python installs the optional CLI; npm distributes Skill/docs only without bin mappings. Existing release assets and global client/install configuration are untouched. This draft changes source interfaces without publishing a version/tag.

Skill instructions guide behavior, not enforce it. Actual Codex validation is authorized only using ChatGPT login in isolated repositories with simulated GitHub, no extra paid API or real test writes. Record multi-turn pauses, observable ordering, partial success and uncertainty separately from mock command regression and unrun real account/device checks.

#20 stays separate; #14 remains closed as not planned, not accepted, and its replacement awaits separate creation. Existing optional overlap workflow startup failure is disclosed separately. Implement through #26–#29 with focused commits, update draft PR only after tests; do not merge or publish.
