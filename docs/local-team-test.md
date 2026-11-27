# Local opt-population collaboration test

For new automated runs, use [SQLite role mailboxes](mailboxes.md). Keep this historical session
unchanged; mocked scheduler tests use temporary repositories and never run the original solver.

For structured author/reviewer feedback and the bounded **CLI** loop, use
[revision-loop.md](revision-loop.md). Desktop setup below does not establish headless CLI
authentication or MCP inheritance. Preserve this historical session; use a fresh destination
without `--publish-seed` for a pending-proposal-only smoke test.

This setup connects Antigravity IDE and DeepSeek Harness Desktop to the same local SQLite state and dedicated knowledge Git repository through separate stdio processes. It adds no network listener or independent client identity. Clients running under one OS account share that identity; distinct task IDs separate their work.

## Provisioning

Use Python 3.12+ with NumPy available for the optional project checks, Node.js 22+ and Git. Run from the application source checkout:

```powershell
python scripts/setup_local_team.py --source ../opt-population-reconstruct --destination .local/opt-population-team --publish-seed --check-project
python scripts/check_local_team.py .local/opt-population-team/session.json
node scripts/install_local_clients.cjs .local/opt-population-team
```

The seed fixture is pinned to source commit `c4e7648039190825f0a8a2db2c8ed1c0b35d4747`. A different revision requires re-inspection and an updated fixture; setup refuses to reuse the historical assertions automatically. The source worktree must be clean. Setup captures committed text files into an independent snapshot and never edits the original project. Existing session destinations are refused. Failed runs remain available for inspection; use a new destination after resolving a failure.

Without `--publish-seed`, setup only creates a pending proposal. With that explicit flag, the operator reviews the source-backed baseline, grants only local publication, publishes four knowledge documents, and prepares three separate tasks and offers. This is an operator-authorized test baseline, not an independently authenticated human review. No seed or proposal is pushed remotely.

Generated state and machine-specific paths stay in ignored `.local/`: `state.sqlite`, `knowledge.git`, `source/`, `source-manifest.json`, `seed-review.json`, `session.json`, `mcp-config.json`, `deepseek-entry.json`, the role prompts, check logs and reports. The captured source excludes binary attachments; it is a fixed text snapshot, not a Git clone. Historical experiment metrics are distinguished from current validation logs.

## Client installation

The installer merges only `opt-team-knowledge` into Antigravity's user MCP JSON and appends one `@deepseek-ai/dsh-mcp-client` row to the DeepSeek desktop profile patch. It uses the existing DeepSeek installation's `js-yaml` parser, preserves unrelated profile text, validates the resulting sequence, and refuses conflicting entries. Original files are backed up under the local session's `client-backups/`; those backups can contain existing configuration secrets and must remain local. Existing model/provider configuration is unchanged. Review `client-install-report.json` for the actual file paths and backups. Restore those backups to remove the integration; do not overwrite unrelated later changes.

The stdio command invokes the npm launcher using explicit Node and Python executable paths. Both `--state` and `AK_DATABASE_URL` name the same SQLite file so an inherited database setting cannot silently select another workspace. Client processes are started by their MCP hosts; no detached server or port is necessary. Reload MCP configuration in each application or restart that application when convenient. Installation does not send prompts, start model runs, or certify that an already open chat has refreshed its tool list.

Configuration references: [Antigravity IDE MCP](https://antigravity.google/docs/mcp?tab=ide), [DeepSeek Harness MCP client](https://github.com/deepseek-ai/deepseek-harness/blob/master/packages/mcp/mcp-client/README.md). Installed versions can differ from current upstream documentation; verify tool discovery in the actual clients before the audit.

## Running the two audits

Give `antigravity-prompt.md` to Antigravity and `deepseek-prompt.md` to DeepSeek Harness. Each prompt includes actual source/knowledge commits, a unique task ID, the source snapshot path, MCP workflow and an output JSON schema. The agents discover tools, announce their code snapshot, load the offer, inspect the project, save command logs, submit one evidence-backed pending proposal, then return the task and knowledge receipt identifiers with findings. Missing MCP access is a blocker, never a reason to edit state files directly.

Agent A audits reversible state, repetition, caller/callee status handling and test gaps. Agent B independently recounts the recorded final CSV, compares metrics, runs short tests and checks CLI exit semantics. No source changes, full-size solver runs, dependency installation, recorded-result overwrites or report regeneration are part of these audit prompts. The coordinator compares both reports, examines the proposals, and separately reviews/grants/publishes accepted findings. If both proposals use the same baseline, publication of the second may require a fresh proposal and review against the new accepted head; never reuse approval across a changed candidate.

The smoke checker runs three real MCP subprocesses concurrently and compares accepted document hashes and offer manifest digests. It also creates and finishes explicitly labeled transport-check tasks. These calls are saved as smoke transcripts, not as provider-model traces. Models and real client UI connections must be verified separately. Ordinary MCP context delivery is not a model-input acknowledgement.
