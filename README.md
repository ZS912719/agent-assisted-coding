# Agent Knowledge

Agent Knowledge helps humans and AI agents share versioned project context, avoid repeated implementation, and coordinate development across sessions and devices. It provides two independently installable CLI/MCP plugins: `ak-local` runs explicitly authorized local agents and manages mailboxes, while `ak-github` accesses GitHub Issues, PRs and commit-pinned shared knowledge without controlling local processes. A separate `ak-sync` component queues execution receipts during GitHub outages and reconciles remote updates after reconnection. Direct DeepSeek API overlap review, local knowledge approval and the read-only HTTPS endpoint remain available; knowledge publication stays under operator control.

The architecture and implementation in Issues #9–#13 have passed their stated local and simulated-API acceptance checks. Real two-device end-to-end acceptance remains open in [Issue #14](https://github.com/ZS912719/agent-knowledge-management/issues/14); passing fixture tests does not establish live provider or multi-account behavior. See the [acceptance matrix](docs/two-plugin-acceptance.md), [architecture specification](docs/two-plugin-architecture.md) and [Decision 0002](docs/decisions/0002-two-plugin-architecture.md) for the tested boundaries.

## Dependencies and deployment

### Install and start only the components you need

Run the following commands from a source checkout with Python 3.12+ and pip. These commands install repository subpackages; they do not depend on a published PyPI release. Node.js is needed only for the [npm launchers](#npm-installation).

| Component | Additional prerequisites | Local state |
| --- | --- | --- |
| `ak-local` | Git for knowledge/workspace operations; the selected agent CLI and its credentials for real agent runs | Local SQLite, mailboxes and execution receipts |
| `ak-github` | GitHub credentials for authenticated API operations; no Git CLI or local agent required | Stateless by default; optional explicit write receipts |
| `ak-sync` | GitHub credentials for remote reconciliation; no Git CLI or local agent required | A private local JSON queue |

For collaboration-only installation and discovery:

```powershell
python -m pip install ./packages/shared-contracts ./packages/github-collaboration
ak-github --repo OWNER/REPO methods
ak-github --repo OWNER/REPO mcp
```

For local-only installation and a local stdio MCP server:

```powershell
python -m pip install ./packages/shared-contracts ./packages/local-execution
ak-local --help
ak-local --state .local/local.sqlite mcp
```

For receipt synchronization without the local execution plugin:

```powershell
python -m pip install ./packages/shared-contracts ./packages/github-collaboration ./packages/sync-coordinator
ak-sync --repo OWNER/REPO --sync-dir .local/sync status
```

Configure your MCP host to launch the corresponding command and arguments. Starting a server or reading an Issue does not grant permission to execute agents or publish progress. See [local execution](docs/local-execution.md) for explicit execution requests and [synchronization](docs/sync-coordinator.md) for receipt ingestion, authorized publication and human reconciliation.

### GitHub-first collaboration (`ak-github`, `ak-sync`, and knowledge branch)

Run `ak-github --repo OWNER/REPO methods` or start the process-free collaboration server with
`ak-github --repo OWNER/REPO mcp`. Configure a private `GH_TOKEN` for API access;
add `--allow-writes` before `mcp` only for authorized progress updates. No Git CLI, SQLite setup, or
external agent CLI harness is needed (see [the GitHub collaboration guide](docs/github-collaboration.md)).
Use [the sync coordinator](docs/sync-coordinator.md) (`ak-sync`) to bridge `ak-local` execution
receipts to `ak-github` across GitHub outages, and [the shared knowledge branch guide](docs/knowledge-branch.md)
for commit-pinned cross-device Markdown retrieval.
Use [the overlap checker](docs/overlap-review.md) for task preflight and pinned PR
analysis. It calls the official DeepSeek API (`deepseek-flash`, `DEEPSEEK_API_KEY`) directly
from Python, returns evidence-backed advisory reports, and reports incomplete checks explicitly.
Configure [GitHub Actions](docs/github-actions.md) to run checks on task readiness and PR updates.
The separate Linux/Windows `GitHub-first checks` workflow validates boundaries and packaging
without model credentials. Use [the GitHub onboarding prompt](docs/prompts/github-onboarding.md)
to connect another device with any stdio MCP client.
Hosted execution and a real two-device acceptance test require separate configured credentials (see [two-plugin acceptance](docs/two-plugin-acceptance.md)).
Start with [the workflow and agent instructions](docs/github-first.md),
[capability index](docs/capabilities.md), and architecture decisions
([Decision 0001](docs/decisions/0001-github-first.md), [Decision 0002](docs/decisions/0002-two-plugin-architecture.md)).
GitHub supplies authenticated shared task storage and a human interface; Markdown keeps team
context portable and reviewable. Local adapters avoid requiring a permanently available host.

### Two-plugin architecture (`ak-local`, `ak-github`, `ak-sync`)

The repository contains four subpackages (`shared-contracts`, `local-execution`, `github-collaboration`, and `sync-coordinator`) implementing two MCP plugins and a separate synchronization component. Each declares its own dependencies and installation boundary; direct DeepSeek API overlap review/CI remains a separate concern:
- **`shared-contracts` (`agent-knowledge-contracts`)**: Pure Python 3.12+ stdlib v1 schemas/validators, error types, canonical digests, and stdio MCP framing (`serve_client`).
- **`local-execution` (`agent-knowledge-local`, `ak-local`)**: Isolated local execution plugin owning code-writing workspace boundaries, all five client adapters (`codex`, `claude`, `deepseek`, `antigravity`, `opencode`), local mailboxes, scheduler, legacy knowledge (`service.py`, `knowledge.py`), read-only HTTPS (`remote.py`), read-only `.local/` inspection/migration, and CLI + Tk GUI human reconciliation ([guide](docs/local-execution.md)).
- **`github-collaboration` (`agent-knowledge-github`, `ak-github`)**: Process-free GitHub Issue, PR, repository context, and commit-pinned knowledge-branch collaboration plugin ([guide](docs/github-collaboration.md)).
- **`sync-coordinator` (`agent-knowledge-sync`, `ak-sync`)**: Decoupled outage queue and remote-read reconciliation bridging `local-execution` receipts to `github-collaboration` ([guide](docs/sync-coordinator.md)).
- **Deprecated compatibility wrappers**: Merged legacy entry points (`ak`, `ak-coordinate`, `ak-schedule`, `ak github`) remain functional in `0.2.0` emitting `DeprecationWarning` (planned removal `1.0.0`).

```mermaid
flowchart LR
    SC["shared-contracts<br/>(v1 contracts, validators, errors, stdio MCP framing)"]
    LE["local-execution (ak-local)<br/>(agents, mailboxes, scheduler, legacy knowledge & remote.py)"]
    SYNC["sync-coordinator (ak-sync)<br/>(offline receipt queue, reconnect & reconciliation)"]
    GC["github-collaboration (ak-github)<br/>(GitHub Issues/PRs & process-free knowledge refs)"]
    REV["Review / CI<br/>(overlap.py, github_ci.py, DeepSeek API)"]
    HANDOFF["Exported execution receipts<br/>(local files, no shared live database)"]

    LE --> SC
    GC --> SC
    SYNC --> SC
    LE -->|"exports"| HANDOFF
    SYNC -->|"reads"| HANDOFF
    SYNC -->|"calls process-free APIs"| GC
    REV --> SC
```

Technology choices and rationale:
- **Independent repository subpackages**: Separating `shared-contracts`, `local-execution`, `github-collaboration`, and `sync-coordinator` lets collaboration-only hosts install with Python 3.12+ stdlib only, without provisioning SQLite, schedulers, or process-control dependencies.
- **Zero-process-control collaboration**: `github-collaboration` forbids `subprocess`, local Git CLI calls, shells, and agent adapters so remote task/knowledge discovery cannot bypass execution boundaries.
- **Decoupled `sync-coordinator`**: Hosting outage queuing and remote-read reconciliation in a separate unidirectional component keeps `local-execution` offline-capable without adding local process duties to `github-collaboration`.
- **Local execution and synchronization facts**: Atomic local attempt reservation blocks duplicate simultaneous launches in the tested same-store paths. Execution outcomes are recorded separately from GitHub progress; uncertain execution requires human reconciliation, while uncertain GitHub writes are read back before being acknowledged or handed to an operator.
- **Entry-point and state compatibility**: The independent entry points (`ak-local`, `ak-github`, `ak-sync`) coexist with the legacy aggregate CLI. `ak`, `ak-coordinate`, `ak-schedule` and legacy `ak github` have a documented deprecation lifecycle; `ak-overlap` remains the separate review entry point. Existing `.local/` SQLite and mailbox state supports read-only inspection and explicit human migration.
- **Legacy local knowledge & read-only HTTPS**: `service.py`, `knowledge.py`, and `remote.py` remain under `local-execution` as a compatibility mode alongside the dedicated knowledge branch (#13).

```mermaid
flowchart LR
    H[People and development agents] --> M[Local MCP / CLI]
    M --> G[GitHub Issues and PRs]
    M --> C[Versioned Markdown context]
    A[GitHub Actions] --> L[Shared CLI]
    L --> O[Direct DeepSeek API overlap review]
    O --> V[Validated report sink]
    V --> R[Evidence report]
    R --> G
```

For the full development installation below, Python 3.12+ and Git are required. The local SQLite/FTS5 implementation has no third-party runtime dependencies. PostgreSQL requires the optional psycopg extra and a separately administered database. Ollama is optional and required only for the instrumented local model host.

```powershell
python -m pip install -e ".[test]"
python -m pytest -q
python -m agent_knowledge --help
```

The `test` extra includes `setuptools` so the offline prefix-install checks can build the subpackages with build isolation disabled. It is a test dependency, not an additional runtime dependency. Use a virtual environment for development; CI creates one before installing the extra so isolation probes use a clean base interpreter.

In host-managed mode, run the host in a trusted OS account with private filesystem permissions. State, Git operations and scheduling remain host-local. The optional remote endpoint is limited to read-only discovery/retrieval; it does not provide remote collaborative writes or distributed scheduling.

### Two-device discovery test

Use [the two-device setup guide](docs/two-device-test.md) to prepare an isolated host space, a
14-day TLS test certificate and a Harness client handoff. OpenSSL is required for preparation;
the listener uses Python's standard library. The second device only needs Harness and its MCP
client plugin; Node.js 22+ additionally runs the supplied no-model probe.

```powershell
python -m agent_knowledge.remote prepare --destination .local/two-device-test --host HOST_IPV4
python -m agent_knowledge.remote serve --config .local/two-device-test/host.json
```

Transfer only the generated `client/` directory privately, trust its certificate in the Harness
process and merge its MCP profile entry. The first milestone is actual remote Harness discovery
of `server_info`, `search` and `impact`; it is separate from automatic worker collaboration.

```mermaid
flowchart LR
    H[Second device: Harness MCP client] -->|TLS + bearer token| R[Host: read-only HTTP MCP]
    R --> A[Server-bound identity + space ACL]
    A --> S[Shared application service]
    L[Host CLI / stdio MCP / scheduler] --> S
    S --> D[(Host-local SQLite)]
    S --> G[Separate knowledge Git repository]
```

SQLite keeps the initial host deployment dependency-free; Git preserves immutable knowledge
history; stdio serves local clients and authenticated HTTPS reaches remote clients. Centralizing
execution preserves the existing workstation locks. PostgreSQL alone does not distribute them.

### Local revision CLI

The optional revision coordinator requires the standalone DeepSeek Harness and Antigravity CLIs,
each configured with the same local stdio MCP state. See [configuration and usage](docs/revision-loop.md).

```powershell
python -m agent_knowledge.coordinator preflight --config .local/loop.json
python -m agent_knowledge.coordinator start --config .local/loop.json --run-dir .local/loop-run
python -m agent_knowledge.coordinator resume --run-dir .local/loop-run
python -m agent_knowledge.coordinator status --run-dir .local/loop-run
python -m agent_knowledge.coordinator stop --run-dir .local/loop-run
```

### npm installation

Node.js 22+ and Python 3.12+ are required for the npm entry points (`ak-github` and `ak-sync` do not require Git; `ak-local` and `ak` require Git for local knowledge/workspace operations). The npm package bundles the Python subpackages and starts them directly; SQLite mode needs no pip installation. Python remains the runtime, and optional Python dependencies such as psycopg must still be installed into the selected interpreter.

From a source checkout:

```powershell
npm install
npm run setup
npm run ak-local -- --help
npm run ak-github -- --repo OWNER/REPO methods
npm run ak-sync -- --help
npm run ak -- --state .local/state.sqlite call create_space --input examples/create-space.json
npm test
npm run test:package
```

`setup` checks Python and Git without downloading or installing either. Python discovery tries `py -3`, `python3`, then `python` on Windows; other platforms try `python3`, then `python`. Set `AK_PYTHON` to an executable path to select an interpreter explicitly. Its value must not contain command-line arguments or surrounding quotes.

Build a portable source archive for team installation:

```powershell
npm pack
npm install --global ./agent-knowledge-0.2.0.tgz
ak-github --check-runtime
ak-local --check-runtime
ak-sync --check-runtime
```

Transfer the archive to each member before running the installation command there. The package is private and is not published to the npm registry. The archive contains source, not a bundled Python runtime or team state. `npm install` has no lifecycle setup scripts; runtime checks happen through `setup` or when `ak` starts.

After installing the archive, configure a stdio MCP host to execute `ak` with arguments `--state`, an explicit state database path, and `mcp`. The caller's working directory determines relative data paths. Keep state outside the installed package so upgrades do not remove it. All existing OS identity, review and host-local mutation boundaries still apply. Installation does not start a network listener or synchronize team state; remote discovery requires the separate explicit setup above.

## Structure

- `packages/shared-contracts/agent_knowledge_contracts/`: pure v1 contract schemas/validators, error hierarchy, canonical digests, and stdio MCP framing (`serve_client`).
- `packages/local-execution/agent_knowledge_local/`: isolated local-execution plugin (`ak-local`), scoped code-writing executor, v1 receipt persistence/export, human reconciliation CLI/Tk GUI, legacy read-only inspection/migration, mailboxes, scheduler, legacy knowledge, and read-only HTTPS (`remote.py`).
- `packages/github-collaboration/agent_knowledge_github/`: process-free GitHub collaboration plugin (`ak-github`) for Issues, PRs, repository context, and commit-pinned knowledge-branch retrieval.
- `packages/sync-coordinator/agent_knowledge_sync/`: decoupled outage queue and reconnect-reconciliation coordinator (`ak-sync`).
- `agent_knowledge/github_tasks.py`, `_git_local.py`, `_compat.py`: compatibility wrappers forwarding legacy `ak` / `ak github` imports and isolating local Git snapshot helpers for review/CI.
- `agent_knowledge/overlap.py`: pinned snapshots, direct DeepSeek API review and evidence validation.
- `agent_knowledge/github_ci.py`, `.github/workflows/`: trusted CI input and report publication.
- `docs/capabilities.md`, `docs/decisions/`, `docs/two-plugin-architecture.md`, `docs/local-execution.md`, `docs/github-collaboration.md`, `docs/sync-coordinator.md`, `docs/knowledge-branch.md`, `docs/two-plugin-acceptance.md`: portable shared context, architecture decisions, v1 handoff contracts, usage guides, and acceptance matrix.

- `agent_knowledge/service.py`: shared application workflows and access checks.
- `agent_knowledge/feedback.py`: structured advisory issue validation and schema.
- `agent_knowledge/coordinator.py`: bounded CLI author/reviewer runs and recovery.
- `agent_knowledge/store.py`: versioned SQLite/PostgreSQL storage and event history.
- `agent_knowledge/knowledge.py`: Markdown schema, immutable snapshots and Git publication.
- `agent_knowledge/client.py`, `cli.py`, `mcp.py`: shared client, operator CLI and stdio MCP.
- `agent_knowledge/remote.py`, `remote_probe.cjs`: read-only HTTPS MCP, isolated setup and client probe.
- `agent_knowledge/host.py`: instrumented local Ollama request host.
- `agent_knowledge/backup.py`, `locking.py`: backup/restore and workstation serialization.
- `scripts/`: isolated demonstration and retrieval evaluation.
- `bin/`, `package.json`: npm packaging, runtime checks and CLI/MCP launcher.
- `tests/`: synthetic repository, workflow, transport and backend contract tests.
- `docs/`: design, workflow and validation status.

Application data defaults to ignored `.local/`. Each knowledge space uses its own Git repository, separate from this application repository.

For a pinned source snapshot, shared local MCP configuration, and two independent audit tasks, see [local team test setup](docs/local-team-test.md).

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

The server supports the pinned MCP `2025-06-18` stdio protocol. It exposes task, retrieval, proposal, structured feedback and offer tools; review, publication grants and model-load acknowledgements are excluded. Installing MCP does not automatically instrument the host.

For agent mutations, first [enable team collaboration and confirm each agent's role](docs/team-onboarding.md).
Configure a unique `--agent-id` or `AK_AGENT_ID` for each MCP client. Before developing, use
`preflight_work`, obtain an exact operator decision, and call `begin_work`. Complete work with
`finish_work` to persist progress and broadcast reported results. The generated
`team-records/<space-digest>/TEAM_KNOWLEDGE.md` lives beside the SQLite database. Check
`record.current` and call `team_status` to retry a failed Markdown update.
Existing legacy MCP reads remain available; unmanaged MCP writes now require this setup.

Open the local plugin settings window with Python/Tk to enable optional unattended scheduling:

```powershell
python -m agent_knowledge --state .local/state.sqlite configure --space-id demo
```

The option defaults to off. See [unattended configuration and usage](docs/unattended-settings.md)
for exact run approval, participant roles, budgets and revocation. The host's MCP connection
settings remain separate.

Back up and restore into a new destination:

```powershell
python -m agent_knowledge --state .local/demo/state.sqlite backup .local/backups/demo
python -m agent_knowledge restore .local/restored --source .local/backups/demo
```

For PostgreSQL, install `.[postgres,test]`, set `AK_DATABASE_URL` for application use, and `AK_TEST_POSTGRES` to an isolated test database for backend contract tests. Do not commit DSNs. PostgreSQL does not enable multi-host operation; its backup requires a separate `pg_dump` workflow.

See [workflow](docs/workflow.md) for operator calls, [revision CLI usage](docs/revision-loop.md)
for client configuration and recovery, and [design](docs/design.md) for the application structure.

For SQLite role mailboxes and the resident local scheduler, configure compatible standalone
clients using [mailbox deployment and usage](docs/mailboxes.md):

```powershell
python -m agent_knowledge.scheduler create --config .local/mailbox-config.json --run-dir .local/mailbox-run
python -m agent_knowledge.scheduler step --run-dir .local/mailbox-run --dry-run
python -m agent_knowledge.scheduler run --run-dir .local/mailbox-run
python -m agent_knowledge.scheduler status --run-dir .local/mailbox-run
```

DeepSeek Harness, Antigravity CLI, Codex CLI, Claude Code and OpenCode 2 can serve as author or reviewer.
See [client setup](docs/mailboxes.md#codex-and-claude-code-clients) and the
[Codex/Claude example](examples/mailbox-codex-claude.json). MCP clients discover their runs using
`list_mailbox_runs` before using the mailbox tools.

For OpenCode connection configuration and team inbox setup, see [OpenCode usage](docs/opencode.md).
Generate a configuration fragment without editing existing client settings:

```powershell
ak --state .local/team/state.sqlite --agent-id opencode-author opencode-config
```
