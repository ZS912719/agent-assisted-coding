# Internal progress and GitHub services

The public optional interface is [agent-collab](optional-tools.md); ordinary Issue/PR operations use [the Skill](../skills/github-agent-collab/SKILL.md) with gh/Git. The former collaboration MCP/server/dispatcher and legacy CLI are removed.

`packages/github-collaboration/agent_knowledge_github/progress.py` retains internal ProgressService for own-author markers, operation/content digest handling, uncertainty and required task snapshots. `api.py` retains REST pagination, repository/input/path/secret checks and auth/rate-limit/read-failure/uncertain-write classification. `knowledge.py` retains pinned reference/document/proposal checks. Internal task reads support synchronization/CI and are not exposed as generic CLI commands.

Equal content never writes. A distinct explicit operation ID with equal content returns rejected_duplicate and actual remote operation metadata. Multiple own-author summaries refuse updates. Remote timeout is uncertain; sync performs read-back and direct publication requires operator reconciliation. Direct progress publication does not inherit queue freshness checks. v1 task digest excludes comments; the Skill must inspect relevant comments.

Optional writes verify gh/token identity and repository; receipts are explicitly selected, validated/backed up before replacement and atomically written. No scheduler, agent runner, database or process control is introduced in these services. Retained fixture tests prove enumerated algorithms, not OS isolation, exactly-once delivery or real multi-device acceptance.
