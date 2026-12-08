"use strict";

const assert = require("node:assert/strict");
const { spawnSync } = require("node:child_process");
const fs = require("node:fs");
const path = require("node:path");
const { test } = require("node:test");
const { findPython, invocation } = require("../bin/runtime.cjs");

const root = path.resolve(__dirname, "..");
const launcher = path.join(root, "bin", "ak.cjs");
const githubLauncher = path.join(root, "bin", "ak-github.cjs");
const syncLauncher = path.join(root, "bin", "ak-sync.cjs");

test("discovery rejects old versions and falls back after unavailable launchers", () => {
  const calls = [];
  const python = findPython({}, "win32", (command) => {
    calls.push(command);
    if (command === "py") return { status: 0, stdout: "3.11\n" };
    if (command === "python3") return { error: new Error("not found") };
    return { status: 0, stdout: "3.12\n" };
  });
  assert.deepEqual(calls, ["py", "python3", "python"]);
  assert.equal(python.command, "python");
});

test("explicit executable paths with spaces are not split or silently replaced", () => {
  const executable = "C:\\Python Runtime\\python.exe";
  const python = findPython({ AK_PYTHON: executable }, "win32", (command, args, options) => {
    assert.equal(command, executable);
    assert.equal(args[0], "-I");
    assert.equal(options.shell, undefined);
    return { status: 0, stdout: "3.13\n" };
  });
  assert.equal(python.command, executable);
  let calls = 0;
  assert.throws(() => findPython({ AK_PYTHON: executable }, "win32", () => {
    calls += 1;
    return { status: 0, stdout: "3.9\n" };
  }), /Python 3.12\+/);
  assert.equal(calls, 1);
});

test("launcher preserves arguments and separates package code from caller data", () => {
  const args = ["--state", "relative data/state.sqlite", "host", "--prompt", "Literal $HOME; `command` text"];
  const [command, parameters] = invocation({ command: "py", prefix: ["-3"] }, args, "package folder");
  assert.equal(command, "py");
  assert.deepEqual(parameters.slice(0, 3), ["-3", "-I", "-c"]);
  assert.equal(parameters[4], "package folder");
  assert.deepEqual(parameters.slice(5), args);
});

test("missing runtime gives an actionable error only on stderr", () => {
  const result = spawnSync(process.execPath, [launcher, "--help"], {
    encoding: "utf8", env: { ...process.env, AK_PYTHON: path.join(root, "nonexistent-python") },
  });
  assert.equal(result.status, 1);
  assert.equal(result.stdout, "");
  assert.match(result.stderr, /AK_PYTHON/);
});

let availablePython;
try { availablePython = findPython(); } catch { /* Integration requires a real Python runtime. */ }

test("real CLI and MCP work outside the source directory with inherited stdio", {
  skip: availablePython ? false : "Python 3.12+ unavailable; set AK_PYTHON to run integration",
}, () => {
  fs.mkdirSync(path.join(root, ".local"), { recursive: true });
  const workspace = fs.mkdtempSync(path.join(root, ".local", "npm-smoke-"));
  try {
    const options = { encoding: "utf8", cwd: workspace, timeout: 30000 };
    const help = spawnSync(process.execPath, [launcher, "--help"], options);
    assert.equal(help.status, 0, help.stderr);
    assert.match(help.stdout, /Run lightweight GitHub task CLI\/MCP/);
    const extracted = spawnSync(process.execPath, [launcher, "methods"], options);
    assert.equal(extracted.status, 1);
    assert.match(extracted.stderr, /stop-being-a-humain-api/);

    const ghCheck = spawnSync(process.execPath, [githubLauncher, "--check-runtime"], options);
    assert.equal(ghCheck.status, 0, ghCheck.stderr);
    assert.match(ghCheck.stderr, /GitHub collaboration runtime ready/);
    const ghHelp = spawnSync(process.execPath, [githubLauncher, "--help"], options);
    assert.equal(ghHelp.status, 0, ghHelp.stderr);
    assert.match(ghHelp.stdout, /usage: ak-github/);
    const messages = [
      { jsonrpc: "2.0", id: 1, method: "initialize", params: { protocolVersion: "2025-06-18" } },
      { jsonrpc: "2.0", method: "notifications/initialized" },
      { jsonrpc: "2.0", id: 2, method: "tools/list" },
    ];
    const ghMcp = spawnSync(process.execPath, [githubLauncher, "--repo", "owner/repo", "mcp"], {
      ...options, input: messages.map((message) => JSON.stringify(message)).join("\n") + "\n",
    });
    assert.equal(ghMcp.status, 0, ghMcp.stderr);
    assert.equal(ghMcp.stderr, "");
    const ghReplies = ghMcp.stdout.trim().split(/\r?\n/).map((line) => JSON.parse(line));
    assert.equal(ghReplies[0].result.serverInfo.name, "agent-knowledge-github");
    const ghNames = ghReplies[1].result.tools.map((tool) => tool.name);
    assert.equal(ghNames.length, 7);
    assert.ok(ghNames.includes("get_knowledge_reference"));
    assert.ok(!ghNames.includes("report_progress"));
    assert.ok(!fs.existsSync(path.join(workspace, ".local")));

    const syncCheck = spawnSync(process.execPath, [syncLauncher, "--check-runtime"], options);
    assert.equal(syncCheck.status, 0, syncCheck.stderr);
    assert.match(syncCheck.stderr, /Sync coordinator runtime ready/);
    const syncHelp = spawnSync(process.execPath, [syncLauncher, "--help"], options);
    assert.equal(syncHelp.status, 0, syncHelp.stderr);
    assert.match(syncHelp.stdout, /usage: ak-sync/);
  } finally {
    fs.rmSync(workspace, { recursive: true, force: true });
  }
});
