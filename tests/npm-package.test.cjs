"use strict";

const assert = require("node:assert/strict");
const { spawnSync } = require("node:child_process");
const fs = require("node:fs");
const path = require("node:path");
const { test } = require("node:test");
const { findPython } = require("../bin/runtime.cjs");

test("packed archive installs offline and exposes a working npm executable", () => {
  findPython();
  const root = path.resolve(__dirname, "..");
  const npm = process.env.npm_execpath;
  assert.ok(npm, "Run this check with npm run test:package");
  fs.mkdirSync(path.join(root, ".local"), { recursive: true });
  const workspace = fs.mkdtempSync(path.join(root, ".local", "npm-package-"));
  const cache = path.join(root, ".local", "npm-cache");
  const consumer = path.join(workspace, "consumer");
  function run(args, cwd = root, input) {
    const result = spawnSync(process.execPath, [npm, "--cache", cache, "--prefix", cwd, ...args], {
      cwd, encoding: "utf8", timeout: 60000, input,
    });
    assert.equal(result.status, 0, result.stderr || result.error?.message);
    return result;
  }
  try {
    const packed = JSON.parse(run(["pack", "--json", "--pack-destination", workspace, "--ignore-scripts"]).stdout);
    const metadata = Array.isArray(packed) ? packed[0] : Object.values(packed)[0];
    const files = metadata.files.map((file) => file.path);
    assert.ok(files.includes("skills/github-agent-collab/SKILL.md"));
    assert.ok(files.includes("skills/github-agent-collab/references/commands.md"));
    assert.ok(files.includes("docs/optional-tools.md"));
    assert.ok(files.includes("docs/prompts/github-mcp-onboarding.md"));
    assert.ok(files.includes("docs/two-device-test.md"));
    assert.ok(files.includes("examples/mailbox-opencode.json"));
    assert.ok(files.includes("docs/opencode.md"));
    assert.ok(files.includes("examples/mailbox-codex-claude.json"));
    assert.ok(files.includes("docs/mailboxes.md"));
    assert.ok(files.includes("bin/ak.cjs"));
    assert.ok(files.includes("bin/ak-github.cjs"));
    assert.ok(files.includes("bin/ak-sync.cjs"));
    assert.ok(files.includes("packages/shared-contracts/pyproject.toml"));
    assert.ok(files.includes("packages/shared-contracts/agent_knowledge_contracts/contracts.py"));
    assert.ok(files.includes("packages/github-collaboration/pyproject.toml"));
    assert.ok(files.includes("packages/github-collaboration/agent_knowledge_github/cli.py"));
    assert.ok(files.includes("packages/github-collaboration/agent_knowledge_github/knowledge.py"));
    assert.ok(files.includes("packages/sync-coordinator/pyproject.toml"));
    assert.ok(files.includes("packages/sync-coordinator/agent_knowledge_sync/cli.py"));
    assert.ok(files.includes("packages/sync-coordinator/agent_knowledge_sync/coordinator.py"));
    assert.ok(files.includes("docs/team-onboarding.md"));
    assert.ok(files.includes("docs/local-execution.md"));
    assert.ok(files.includes("docs/two-plugin-architecture.md"));
    assert.ok(files.includes("examples/mailbox-managed.json"));
    assert.ok(files.includes("examples/local-execution-request.json"));
    assert.ok(files.includes("docs/unattended-settings.md"));
    assert.ok(files.includes("agent_knowledge/github_tasks.py"));
    assert.ok(files.includes("agent_knowledge/overlap.py"));
    assert.ok(files.includes("agent_knowledge/overlap_report.py"));
    assert.ok(files.includes("docs/github-first.md"));
    assert.ok(files.includes("docs/capabilities.md"));
    assert.ok(files.includes("docs/two-plugin-architecture.md"));
    assert.ok(files.includes("docs/decisions/0002-two-plugin-architecture.md"));
    assert.ok(files.includes("docs/prompts/github-onboarding.md"));
    assert.ok(files.every((file) => /^(README\.md|package\.json|pyproject\.toml|agent_knowledge\/[^/]+\.py|packages\/shared-contracts\/(pyproject\.toml|agent_knowledge_contracts\/[^/]+\.py)|packages\/github-collaboration\/(pyproject\.toml|agent_knowledge_github\/[^/]+\.py)|packages\/sync-coordinator\/(pyproject\.toml|agent_knowledge_sync\/[^/]+\.py)|bin\/[^/]+\.cjs|examples\/[^/]+\.json|skills\/github-agent-collab\/(SKILL\.md|references\/[^/]+\.md)|docs\/(decisions|prompts)\/[^/]+\.md|docs\/(design|workflow|local-team-test|revision-loop|mailboxes|opencode|two-device-test|team-onboarding|unattended-settings|local-execution|github-collaboration|sync-coordinator|knowledge-branch|two-plugin-acceptance|two-plugin-architecture|validation|github-first|github-actions|overlap-review|capabilities|optional-tools)\.md)$/.test(file)));
    fs.mkdirSync(consumer);
    fs.writeFileSync(path.join(consumer, "package.json"), JSON.stringify({ name: "archive-consumer", private: true }));
    run(["install", "--offline", "--ignore-scripts", "--no-audit", "--no-fund", path.join(workspace, metadata.filename)], consumer);
    const pkgRoot = path.join(consumer, "node_modules", "agent-knowledge");
    for (const docRel of [
      "README.md",
      "skills/github-agent-collab/SKILL.md",
      "skills/github-agent-collab/references/commands.md",
      "docs/optional-tools.md",
      "docs/prompts/github-onboarding.md",
      "docs/prompts/github-mcp-onboarding.md",
      "docs/decisions/0003-skill-first-collaboration.md",
      "docs/capabilities.md",
      "docs/github-first.md",
      "docs/decisions/0002-two-plugin-architecture.md",
      "docs/two-plugin-architecture.md",
    ]) {
      const docPath = path.join(pkgRoot, docRel);
      assert.ok(fs.existsSync(docPath), `Missing packaged doc: ${docRel}`);
      const content = fs.readFileSync(docPath, "utf8");
      for (const match of content.matchAll(/\[[^\]]+\]\(([^)#]+)(?:#[^)]*)?\)/g)) {
        const target = match[1];
        if (/^https?:\/\//.test(target)) continue;
        const resolved = path.resolve(path.dirname(docPath), target);
        assert.ok(
          resolved === pkgRoot || resolved.startsWith(pkgRoot + path.sep),
          `Link escapes packaged root in ${docRel}: ${target}`
        );
        assert.ok(fs.existsSync(resolved), `Broken relative link in packaged ${docRel}: ${target}`);
      }
    }
    const help = run(["exec", "--offline", "--", "ak", "--help"], consumer);
    assert.match(help.stdout, /usage: ak/);
    assert.match(help.stdout, /github/);
    assert.ok(!fs.existsSync(path.join(consumer, ".local")));
    const ghMethods = run(["exec", "--offline", "--", "ak-github", "--repo", "owner/repo", "methods"], consumer);
    const ghToolNames = JSON.parse(ghMethods.stdout).map((t) => t.name);
    assert.equal(ghToolNames.length, 7);
    assert.ok(ghToolNames.includes("get_knowledge_reference"));
    assert.ok(!ghToolNames.includes("report_progress"));
    assert.ok(!fs.existsSync(path.join(consumer, ".local")));
    const syncHelp = run(["exec", "--offline", "--", "ak-sync", "--help"], consumer);
    assert.match(syncHelp.stdout, /usage: ak-sync/);
    const github = run(["exec", "--offline", "--", "ak", "github", "--repo", "owner/repo", "methods"], consumer);
    assert.equal(JSON.parse(github.stdout).length, 4);
    assert.ok(!fs.existsSync(path.join(consumer, ".local")));
  } finally {
    fs.rmSync(workspace, { recursive: true, force: true });
  }
});
