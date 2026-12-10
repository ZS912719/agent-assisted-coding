# Decision 0003: Skill-first collaboration

Status: implementation in review; merge and release are not authorized.

## Context

Supported coding agents can run gh and Git. Mandatory MCP installation duplicates ordinary GitHub queries and adds setup that is unnecessary for the task/context workflow. Deterministic progress and recovery logic still has value.

## Decision

Distribute `skills/github-agent-collab` as the default workflow. Use gh/Git for Issue/PR discovery, creation, comments and fixed-commit Markdown. Keep optional Python CLI utilities for checked knowledge retrieval, own-author progress summaries, durable synchronization and advisory model review. MCP is a compatible optional adapter, not a prerequisite.

Retain existing commands, imports, MCP tools, schemas, versions, queues and receipts in this first pass. Do not remove the legacy wrapper used by CI. Do not migrate client settings or data, publish knowledge, repair #20, merge or release. Knowledge may live beside code or on an existing branch; base use does not require the separate branch convention.

## Consequences

- Base use requires gh/Git and an authorized coding agent; development/package tests still require their existing runtimes.
- A Skill guides decisions but does not enforce compliance, consensus, exclusive execution or permission checks. Existing gh/Git authentication remains necessary.
- Plain comments trade automatic idempotency/recovery for a smaller setup; uncertain writes need read-back. Users needing a durable queue opt into ak-sync.
- Compatibility retains code/package maintenance cost; physical deletion or a removal deadline needs a separately reviewed migration task.
- The old two-plugin separation remains a guarantee of the optional collaboration runtime, not a restriction against the base workflow invoking Git/gh.
- #14 is closed as not planned by explicit user direction, not accepted. Real physical two-device/account acceptance remains unrun and waits for a later separately created task. #20 remains independent.

Related implementation: #26 Skill, #27 default documentation, #28 optional CLI, #29 migration verification. This decision changes the default interface in Decisions 0001/0002; it does not replace existing wire contracts or historical evidence.
