"use strict";
const assert = require("node:assert/strict");
const { spawnSync } = require("node:child_process");
const fs = require("node:fs");
const path = require("node:path");
const { test } = require("node:test");

test("Skill archive has no executable, runtime or private state, and resolves active links", () => {
  const root = path.resolve(__dirname, "..");
  const npm = process.env.npm_execpath;
  assert.ok(npm, "Run with npm run test:package");
  fs.mkdirSync(path.join(root, ".local"), { recursive: true });
  const workspace = fs.mkdtempSync(path.join(root, ".local", "skill-package-"));
  const consumer = path.join(workspace, "consumer");
  function run(args, cwd = root) {
    const result = spawnSync(process.execPath, [npm, "--cache", path.join(workspace, "cache"), ...args], { cwd, encoding: "utf8", timeout: 60000 });
    assert.equal(result.status, 0, result.stderr || result.error?.message);
    return result.stdout;
  }
  try {
    const packed = JSON.parse(run(["pack", "--json", "--pack-destination", workspace, "--ignore-scripts"]));
    const metadata = Array.isArray(packed) ? packed[0] : Object.values(packed)[0];
    const files = metadata.files.map((file) => file.path);
    for (const required of ["skills/github-agent-collab/SKILL.md", "skills/github-agent-collab/references/commands.md", "skills/github-agent-collab/references/acceptance.md", "docs/optional-tools.md"]) assert.ok(files.includes(required), required);
    assert.ok(files.every((file) => /^(README\.md|package\.json|skills\/github-agent-collab\/(SKILL\.md|references\/[^/]+\.md)|docs\/.+\.md|examples\/[^/]+\.json)$/.test(file)));
    fs.mkdirSync(consumer);
    fs.writeFileSync(path.join(consumer, "package.json"), JSON.stringify({ name: "skill-consumer", private: true }));
    run(["install", "--offline", "--ignore-scripts", "--no-audit", "--no-fund", path.join(workspace, metadata.filename)], consumer);
    const installed = path.join(consumer, "node_modules", "agent-knowledge");
    const pkg = JSON.parse(fs.readFileSync(path.join(installed, "package.json"), "utf8"));
    assert.equal(pkg.bin, undefined);
    assert.ok(!fs.existsSync(path.join(consumer, "node_modules", ".bin")));
    for (const relative of ["README.md", "skills/github-agent-collab/SKILL.md", "docs/optional-tools.md", "docs/github-first.md", "docs/capabilities.md", "docs/collaboration-lifecycle.md", "docs/audits/2026-12-11-codex-skill-behavior.md", "docs/decisions/0003-skill-first-collaboration.md"]) {
      const location = path.join(installed, relative);
      for (const match of fs.readFileSync(location, "utf8").matchAll(/\[[^\]]+\]\(([^)#]+)(?:#[^)]*)?\)/g)) {
        const target = match[1];
        if (/^https?:\/\//.test(target)) continue;
        const resolved = path.resolve(path.dirname(location), target);
        assert.ok(resolved.startsWith(installed + path.sep), `Escaping link: ${target}`);
        assert.ok(fs.existsSync(resolved), `Broken installed link: ${relative} -> ${target}`);
      }
    }
  } finally { fs.rmSync(workspace, { recursive: true, force: true }); }
});
