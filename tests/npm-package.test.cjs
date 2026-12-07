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
    assert.ok(files.includes("agent_knowledge/service.py"));
    assert.ok(files.includes("agent_knowledge/mailbox.py"));
    assert.ok(files.includes("agent_knowledge/scheduler.py"));
    assert.ok(files.includes("agent_knowledge/adapters.py"));
    assert.ok(files.includes("agent_knowledge/opencode.py"));
    assert.ok(files.includes("agent_knowledge/remote.py"));
    assert.ok(files.includes("agent_knowledge/remote_probe.cjs"));
    assert.ok(files.includes("docs/two-device-test.md"));
    assert.ok(files.includes("examples/mailbox-opencode.json"));
    assert.ok(files.includes("docs/opencode.md"));
    assert.ok(files.includes("examples/mailbox-codex-claude.json"));
    assert.ok(files.includes("docs/mailboxes.md"));
    assert.ok(files.includes("bin/ak.cjs"));
    assert.ok(files.includes("bin/ak-local.cjs"));
    assert.ok(files.includes("bin/ak-github.cjs"));
    assert.ok(files.includes("bin/ak-sync.cjs"));
    assert.ok(files.includes("packages/shared-contracts/pyproject.toml"));
    assert.ok(files.includes("packages/shared-contracts/agent_knowledge_contracts/contracts.py"));
    assert.ok(files.includes("packages/local-execution/pyproject.toml"));
    assert.ok(files.includes("packages/local-execution/agent_knowledge_local/cli.py"));
    assert.ok(files.includes("packages/local-execution/agent_knowledge_local/executor.py"));
    assert.ok(files.includes("packages/local-execution/agent_knowledge_local/remote_probe.cjs"));
    assert.ok(files.includes("packages/github-collaboration/pyproject.toml"));
    assert.ok(files.includes("packages/github-collaboration/agent_knowledge_github/cli.py"));
    assert.ok(files.includes("packages/github-collaboration/agent_knowledge_github/knowledge.py"));
    assert.ok(files.includes("packages/sync-coordinator/pyproject.toml"));
    assert.ok(files.includes("packages/sync-coordinator/agent_knowledge_sync/cli.py"));
    assert.ok(files.includes("packages/sync-coordinator/agent_knowledge_sync/coordinator.py"));
    assert.ok(files.includes("docs/team-onboarding.md"));
    assert.ok(files.includes("docs/local-execution.md"));
    assert.ok(files.includes("docs/two-plugin-architecture.md"));
    assert.ok(files.includes("agent_knowledge/automation.py"));
    assert.ok(files.includes("agent_knowledge/settings.py"));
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
    assert.ok(files.every((file) => /^(README\.md|package\.json|pyproject\.toml|agent_knowledge\/[^/]+\.py|agent_knowledge\/remote_probe\.cjs|packages\/shared-contracts\/(pyproject\.toml|agent_knowledge_contracts\/[^/]+\.py)|packages\/local-execution\/(pyproject\.toml|agent_knowledge_local\/([^/]+\.py|remote_probe\.cjs))|packages\/github-collaboration\/(pyproject\.toml|agent_knowledge_github\/[^/]+\.py)|packages\/sync-coordinator\/(pyproject\.toml|agent_knowledge_sync\/[^/]+\.py)|bin\/[^/]+\.cjs|examples\/[^/]+\.json|docs\/(decisions|prompts)\/[^/]+\.md|docs\/(design|workflow|local-team-test|revision-loop|mailboxes|opencode|two-device-test|team-onboarding|unattended-settings|local-execution|github-collaboration|sync-coordinator|knowledge-branch|two-plugin-acceptance|two-plugin-architecture|validation|github-first|github-actions|overlap-review|capabilities)\.md)$/.test(file)));
    fs.mkdirSync(consumer);
    fs.writeFileSync(path.join(consumer, "package.json"), JSON.stringify({ name: "archive-consumer", private: true }));
    run(["install", "--offline", "--ignore-scripts", "--no-audit", "--no-fund", path.join(workspace, metadata.filename)], consumer);
    const pkgRoot = path.join(consumer, "node_modules", "agent-knowledge");
    for (const docRel of [
      "README.md",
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
    assert.match(help.stdout, /configure/);
    const localHelp = run(["exec", "--offline", "--", "ak-local", "--help"], consumer);
    assert.match(localHelp.stdout, /usage: ak-local/);
    assert.match(localHelp.stdout, /reconcile/);
    assert.ok(!fs.existsSync(path.join(consumer, ".local")));
    const localMethods = run(["exec", "--offline", "--", "ak-local", "--state", "local-methods.sqlite", "methods"], consumer);
    const localToolNames = JSON.parse(localMethods.stdout).map((t) => t.name);
    assert.equal(localToolNames.length, 30);
    assert.ok(localToolNames.includes("list_execution_receipts"));
    assert.ok(!localToolNames.includes("list_tasks"));
    const ghMethods = run(["exec", "--offline", "--", "ak-github", "--repo", "owner/repo", "methods"], consumer);
    const ghToolNames = JSON.parse(ghMethods.stdout).map((t) => t.name);
    assert.equal(ghToolNames.length, 7);
    assert.ok(ghToolNames.includes("get_knowledge_reference"));
    assert.ok(!ghToolNames.includes("report_progress"));
    assert.ok(!fs.existsSync(path.join(consumer, ".local")));
    const syncHelp = run(["exec", "--offline", "--", "ak-sync", "--help"], consumer);
    assert.match(syncHelp.stdout, /usage: ak-sync/);
    const generated = run(["exec", "--offline", "--", "ak", "--state", "opencode.sqlite", "--agent-id", "opencode-a", "opencode-config"], consumer);
    const server = JSON.parse(generated.stdout).mcp.servers["team-knowledge"];
    assert.equal(server.type, "local");
    assert.ok(!fs.existsSync(path.join(consumer, "opencode.sqlite")));
    const installed = path.join(consumer, "node_modules", "agent-knowledge", "bin", "ak.cjs");
    const github = run(["exec", "--offline", "--", "ak", "github", "--repo", "owner/repo", "methods"], consumer);
    assert.equal(JSON.parse(github.stdout).length, 4);
    assert.ok(!fs.existsSync(path.join(consumer, ".local")));
    const messages = [
      { jsonrpc: "2.0", id: 1, method: "initialize", params: { protocolVersion: "2025-06-18" } },
      { jsonrpc: "2.0", method: "notifications/initialized" },
      { jsonrpc: "2.0", id: 2, method: "tools/list" },
    ];
    const mcp = spawnSync(process.execPath, [installed, "--state", "team-test.sqlite", "mcp"], {
      cwd: consumer, encoding: "utf8", timeout: 30000,
      input: messages.map((message) => JSON.stringify(message)).join("\n") + "\n",
    });
    assert.equal(mcp.status, 0, mcp.stderr);
    assert.equal(mcp.stderr, "");
    const replies = mcp.stdout.trim().split(/\r?\n/).map((line) => JSON.parse(line));
    assert.equal(replies.length, 2);
    assert.ok(replies[1].result.tools.some((tool) => tool.name === "propose"));
    assert.ok(!replies[1].result.tools.some((tool) => tool.name === "grant"));
    assert.ok(fs.existsSync(path.join(consumer, "team-test.sqlite")));
    assert.ok(!fs.existsSync(path.join(consumer, "node_modules", "agent-knowledge", ".local")));
    const connected = spawnSync(server.command[0], server.command.slice(1), {
      cwd: workspace, encoding: "utf8", timeout: 30000, env: { ...process.env, ...server.environment },
      input: messages.map((message) => JSON.stringify(message)).join("\n") + "\n",
    });
    assert.equal(connected.status, 0, connected.stderr);
    assert.ok(fs.existsSync(path.join(consumer, "opencode.sqlite")));
  } finally {
    fs.rmSync(workspace, { recursive: true, force: true });
  }
});
