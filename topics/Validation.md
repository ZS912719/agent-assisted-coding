# Validation and recovery

The 2026-11-07 source report records 29 passing tests and two PostgreSQL skips. It also records a live loopback Ollama smoke test with synthetic data, a stdio MCP smoke test, and a wheel import and CLI smoke test. Treat those as dated observations. Remote knowledge publication tests used disposable local Git remotes.

On 2026-11-13, the `09368ad` checkout passed 26 tests in the sandbox. Three affected Git and filesystem cases passed when rerun outside the sandbox with a shorter temporary path. Two PostgreSQL tests remained skipped.

SQLite backups include database state and Git bundles with pending proposal refs. Restore verifies checksums and Git objects. PostgreSQL backup requires separate tooling and validation.

Source at `09368ad`: `docs/validation.md`, `agent_knowledge/backup.py`, `tests/test_workflow.py`, `tests/test_transports.py`.
