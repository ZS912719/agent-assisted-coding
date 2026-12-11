# Optional agent-collab utilities

The [base Skill](../skills/github-agent-collab/SKILL.md) uses gh/Git. Install the root Python package as described in [README](../README.md) only for the following utilities. There is one public executable, no MCP and no generic method dispatcher. Internal component distributions retain their names/data validators but have no CLI entry points. No old command or Python import compatibility is promised.

## Interfaces

Use global options **before** the functional command:

```sh
agent-collab --repo OWNER/REPO progress inspect --issue 123
agent-collab --repo OWNER/REPO --allow-writes progress publish --input .local/progress.json
agent-collab --repo OWNER/REPO knowledge check --input .local/knowledge-reference-request.json
agent-collab --repo OWNER/REPO knowledge read --input .local/knowledge-document-request.json
agent-collab --repo OWNER/REPO --sync-dir .local/sync sync status
agent-collab --repo OWNER/REPO --sync-dir .local/sync sync enqueue --input .local/intent.json
agent-collab --repo OWNER/REPO --sync-dir .local/sync sync ingest --handoff-dir .local/handoff
agent-collab --repo OWNER/REPO --sync-dir .local/sync --allow-writes sync run
agent-collab --repo OWNER/REPO --sync-dir .local/sync sync resolve SYNC_ID --decision acknowledge_remote --note "Verified remotely" --actor LOGIN
agent-collab --repo OWNER/REPO --sync-dir .local/sync knowledge proposal queue --input .local/proposal.json
agent-collab --repo OWNER/REPO --sync-dir .local/sync knowledge proposal check
```

Edit [progress](../examples/github-progress.json), [knowledge reference](../examples/github-knowledge-ref.json) and [intent](../examples/sync-progress-intent.json) examples for the actual confirmed task. Input files are UTF-8 JSON objects; `--input -` reads stdin. A document request supplies full knowledge_commit, path and optional expected_sha256 from a resolved reference. No implicit knowledge branch creation or publication occurs. Proposal queue/check only records and checks proposals for human review.

`progress inspect` returns the authenticated author's matching summaries and the v1 task digest needed by a queued intent; it is not a general Issue browser. v1 task digest includes number/title/body/state and excludes comments; use Skill comment inspection for changing requirements. Equal progress content is a no-op; a different requested operation ID with equal content yields terminal rejected_duplicate with the actual remote ID, never a false publication claim.

## Authentication and failure behavior

REST utilities support github.com, using GH_TOKEN or GITHUB_TOKEN privately. gh authentication is separate. Before remote progress/sync writes, the CLI reads current gh login on github.com, compares the REST login and verifies repository identity. Mismatch or missing identity stops writes. Read operations use the REST identity and do not claim it equals gh. Base Skill can target its explicitly verified GitHub host through gh; optional enterprise REST support is outside this version.

The host defaults to GH_HOST when set, otherwise github.com. An unsupported active host is refused before REST access; use `--host github.com` only when intentionally selecting that host. The CLI never silently redirects an enterprise-host task to a same-named github.com repository.

stdout contains JSON and stderr contains sanitized diagnostics. Exit codes: 0 completed/unchanged/terminal duplicate (inspect outcome), 1 remote/auth failure, 2 invalid input/local state or command, 3 incomplete/unavailable/uncertain result or human reconciliation. A duplicate is not a new successful publication. An incomplete review is not a clean verdict.

Existing author/repository/path/size validation, rate-limit/auth distinction, timeout uncertainty and stale queue protection remain. Direct publication is not a durable queue and does not have sync's stale-target preflight. Unknown writes require remote read-back before retry. Sync run is one pass, not a daemon; backoff is bounded and confirmed absence still needs explicit repost authorization through resolve. Uncertain local execution is never replayed.

## Existing data

Use an explicit --sync-dir for all sync/proposal operations. Read/status validates recognized v1 JSON without writing. Before mutation, recognized state is copied byte-for-byte to a private sibling `<directory>.backups/<unique-id>`; backup failure stops before queue changes. Progress receipt destinations are similarly validated/backed up before replacement, with atomic receipt writes. Operation IDs, payload/task digests, sequence numbers and terminal states retain their meaning. No automatic schema migration or startup replay occurs.

Unknown versions, corrupt files, symbolic links or unrecognized directory content stop processing and preserve originals. Do not point --sync-dir or --receipts-dir at a general source/home directory. Backups and queues are private; keep them ignored and never publish them. Existing local progress receipts are hints, not proof of remote success. [Sync policy](sync-coordinator.md) and [knowledge policy](knowledge-branch.md) describe retained v1 protections; nested-index repair #20 is separate.

## Advisory review

Prepare review subject JSON from confirmed gh task/PR data, relevant comments and related work; record its source revisions. Then explicitly authorize a provider run:

```sh
agent-collab --repo OWNER/REPO review run --checkout . --mode task --base SOURCE_SHA --subject .local/subject.json --config .local/review-config.json --destination .local/new-review
```

PR mode also specifies exact --head. Provider credentials/configuration are described in [review policy](overlap-review.md). Model function-call schemas and report validation remain internal; no MCP report service exists. [Actions](github-actions.md) uses trusted internal prepare/fetch/review/publish modules and separate permissions. Its existing startup failure is not counted as passing, and no model calls are added to onboarding or CI regression.
