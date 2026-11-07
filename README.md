# Agent Knowledge

## Dependencies and deployment

Python 3.12+ and Git are required. The local SQLite/FTS5 implementation has no third-party runtime dependencies. PostgreSQL requires the optional psycopg extra and a separately administered database. Ollama is optional and required only for the instrumented local model host.

```powershell
python -m pip install -e ".[test]"
python -m pytest -q
python -m agent_knowledge --help
```

Run in a trusted OS account with private filesystem permissions. This version is a local application; it has no authenticated multi-user network service.

## Structure

- `agent_knowledge/service.py`: shared application workflows and access checks.
- `agent_knowledge/store.py`: versioned SQLite/PostgreSQL storage and event history.
- `agent_knowledge/knowledge.py`: Markdown schema, immutable snapshots and Git publication.
- `agent_knowledge/client.py`, `cli.py`, `mcp.py`: shared client, operator CLI and stdio MCP.
- `agent_knowledge/host.py`: instrumented local Ollama request host.
- `agent_knowledge/backup.py`, `locking.py`: backup/restore and workstation serialization.
- `scripts/`: isolated demonstration and retrieval evaluation.
- `tests/`: synthetic repository, workflow, transport and backend contract tests.
- `docs/`: design, workflow and validation status.

Application data defaults to ignored `.local/`. Each knowledge space uses its own Git repository, separate from this application repository.

## Invocation

Create a complete synthetic local workspace; this uses a clearly identified automated demo review policy and does not call a model:

```powershell
python scripts/demo.py --destination .local/demo
python scripts/evaluate.py .local/demo
```

To exercise the actual installed Ollama model host, use a new destination and an already installed model:

```powershell
python scripts/demo.py --destination .local/model-demo --model YOUR_INSTALLED_MODEL
```

Call a shared application operation with a UTF-8 JSON input file:

```powershell
python -m agent_knowledge --state .local/state.sqlite call create_space --input examples/create-space.json
python -m agent_knowledge --state .local/state.sqlite call start_task --input examples/start-task.json
python -m agent_knowledge --state .local/state.sqlite methods
```

Edit example team/project values before use. `repository` is resolved relative to the invoking directory. Identity defaults to the OS account; caller-supplied reviewer/owner fields are not supported. See [workflow](docs/workflow.md) for proposal, review, publication, context and editor instructions.

Run the guidance-mode MCP server by configuring a host to launch the following command in this project directory:

```powershell
python -m agent_knowledge --state .local/state.sqlite mcp
```

The server supports the pinned MCP `2025-06-18` stdio protocol. It exposes task, retrieval, draft, proposal and offer tools; review, publication grants and model-load acknowledgements are excluded. Installing MCP does not automatically instrument the host.

Back up and restore into a new destination:

```powershell
python -m agent_knowledge --state .local/demo/state.sqlite backup .local/backups/demo
python -m agent_knowledge restore .local/restored --source .local/backups/demo
```

For PostgreSQL, install `.[postgres,test]`, set `AK_DATABASE_URL` for application use, and `AK_TEST_POSTGRES` to an isolated test database for backend contract tests. Do not commit DSNs. PostgreSQL does not enable multi-host operation; its backup requires a separate `pg_dump` workflow.

## Project progress

Version 0.1 implements local reviewed knowledge publication, fixed-snapshot FTS/relationship retrieval, collaboration state, context offers, an Ollama host adapter, stdio MCP and SQLite backup/restore. The application source repository is [agent-knowledge-management](https://github.com/ZS912719/agent-knowledge-management). Knowledge publication code requires an explicit target-specific grant; automated tests use only disposable local bare remotes. Source-code delivery does not authorize knowledge publication, deployment or a public release.

See [design and boundaries](docs/design.md) and [validation status](docs/validation.md) for tested behavior and remaining work. Semantic retrieval, notifications, Obsidian plugins, authenticated multi-user service mode and distributed PostgreSQL operation are later stages.
