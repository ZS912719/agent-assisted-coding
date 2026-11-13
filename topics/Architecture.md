# Architecture and trust

Each space uses a bare Git repository for accepted Markdown. The state database records the accepted head, review history, publication attempts, task epochs, and events. The search index derives from authorized documents at a fixed accepted commit.

The supported deployment is a single workstation using local OS identity. Space ACLs precede document reads, and document ACLs can further restrict access. The CLI exposes operator actions, while MCP exposes agent guidance. Code running as the same OS account can bypass these cooperative boundaries.

A workstation process lock serializes mutations and Git publication. Aggregate versions reject stale writes. Task leases add an independent fencing token. Git and network operations run outside SQL transactions. PostgreSQL does not imply multi-host operation.

Source at `09368ad`: `docs/design.md`, `agent_knowledge/store.py`, `agent_knowledge/locking.py`.
