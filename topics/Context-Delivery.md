# Context retrieval and delivery

Search uses lexical FTS5 over authorized documents at an exact accepted commit. Impact traversal follows explicit source, evidence, and document relations. The in-memory index rebuilds per query.

A context offer binds a task epoch and code snapshot to an accepted knowledge commit. Each selected document has a version, path, SHA-256, and exact byte count. Unknown applicability fails closed. Restart or compaction requires a new epoch and offer.

Loading an offer records delivery to the caller. The built-in Ollama adapter records the actual request manifest after a successful response. Failed responses leave delivery unknown. MCP provides guidance offers and does not issue model-input receipts.

Source at `09368ad`: `docs/design.md`, `docs/workflow.md`, `agent_knowledge/service.py`, `agent_knowledge/host.py`, `agent_knowledge/mcp.py`.
