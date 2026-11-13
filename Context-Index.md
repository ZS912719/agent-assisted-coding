# Context index

Start with one topic based on the task. Read its cited source before changing behavior, and check the current `main` revision before reusing a dated claim.

| Task or search terms | Read first | Source paths on `main` |
| --- | --- | --- |
| Authority, Git, SQLite, PostgreSQL, ACL, leases, concurrency | [Architecture and trust](topics/Architecture.md) | `docs/design.md`, `agent_knowledge/store.py`, `agent_knowledge/locking.py` |
| Evidence, candidate, approval digest, grant, publish, retry | [Knowledge lifecycle](topics/Knowledge-Lifecycle.md) | `docs/workflow.md`, `agent_knowledge/service.py`, `agent_knowledge/knowledge.py` |
| Search, FTS5, impact, offer, manifest, MCP, Ollama | [Context retrieval and delivery](topics/Context-Delivery.md) | `agent_knowledge/service.py`, `agent_knowledge/mcp.py`, `agent_knowledge/host.py` |
| Test coverage, backup, restore, live validation, limitations | [Validation and recovery](topics/Validation.md) | `docs/validation.md`, `agent_knowledge/backup.py`, `tests/` |
| Agent rules, Ponytail, development instructions | [Implementation prompts](Implementation-Prompts.md) | `AGENTS.md`, `docs/implementation-prompts.md` |

Source baseline: `09368ad6bb8ec17f0bfe5e3c8fbe5c8f45d5de3e`. Read any source path directly from this checkout with `git show 09368ad:<path>` (for example, `git show 09368ad:docs/design.md`). For retrieval, index the topic notes by Markdown heading and retain the note path and source revision with each excerpt.
