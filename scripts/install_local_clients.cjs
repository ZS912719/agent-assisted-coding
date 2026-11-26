#!/usr/bin/env node
"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");

function install(sessionFolder) {
  const session = path.resolve(sessionFolder);
  const server = JSON.parse(fs.readFileSync(path.join(session, "mcp-config.json"), "utf8"));
  const row = JSON.parse(fs.readFileSync(path.join(session, "deepseek-entry.json"), "utf8"));
  const profile = path.join(os.homedir(), ".dsh", "profiles", "desktop");
  const yaml = require(path.join(profile, "node_modules", "js-yaml"));
  const antigravity = path.join(os.homedir(), ".gemini", "config", "mcp_config.json");
  const deepseek = path.join(profile, "cordis.patch.yml");
  const originals = [antigravity, deepseek].map((file) => ({ file, bytes: fs.existsSync(file) ? fs.readFileSync(file) : null }));
  const text = (item) => item.bytes?.toString("utf8").replace(/^\uFEFF/, "") || "";
  const originalAg = text(originals[0]);
  const config = originalAg.trim() ? JSON.parse(originalAg) : {};
  if (!config || Array.isArray(config) || typeof config !== "object") throw new Error("Antigravity config must be an object");
  config.mcpServers ??= {};
  if (!config.mcpServers || Array.isArray(config.mcpServers) || typeof config.mcpServers !== "object") throw new Error("mcpServers must be an object");
  const name = "opt-team-knowledge";
  if (config.mcpServers[name]) assert.deepEqual(config.mcpServers[name], server.mcpServers[name], "Existing server differs; inspect it before replacing");
  config.mcpServers[name] = server.mcpServers[name];
  const originalDsh = text(originals[1]);
  const rows = originalDsh.trim() ? yaml.load(originalDsh) : [];
  if (!Array.isArray(rows)) throw new Error("DeepSeek desktop patch must be a YAML sequence");
  const existing = rows.find((item) => item.id === row.id);
  let patchedDsh = originalDsh;
  if (existing) {
    assert.deepEqual(existing, row, "Existing DeepSeek row differs; inspect it before replacing");
  } else {
    if (rows.some((item) => item.config?.serverName === name)) throw new Error("Duplicate DeepSeek MCP server name");
    patchedDsh = rows.length ? originalDsh.trimEnd() + "\n" + yaml.dump([row], { lineWidth: -1, noRefs: true }) : yaml.dump([row], { lineWidth: -1, noRefs: true });
  }
  assert.deepEqual(yaml.load(patchedDsh), existing ? rows : [...rows, row]);
  const replacements = [JSON.stringify(config, null, 2) + "\n", patchedDsh];
  const backups = path.join(session, "client-backups");
  fs.mkdirSync(backups, { recursive: true });
  const report = [];
  for (const [index, original] of originals.entries()) {
    const backup = path.join(backups, index === 0 ? "antigravity-mcp-config.original" : "deepseek-cordis-patch.original");
    if (original.bytes !== null && !fs.existsSync(backup)) fs.writeFileSync(backup, original.bytes, { flag: "wx", mode: 0o600 });
    const current = fs.existsSync(original.file) ? fs.readFileSync(original.file) : null;
    assert.deepEqual(current, original.bytes, "Client config changed during installation; retry after inspecting it");
    fs.mkdirSync(path.dirname(original.file), { recursive: true });
    const temporary = original.file + ".opt-team-tmp";
    fs.writeFileSync(temporary, replacements[index], { flag: "wx", mode: 0o600 });
    fs.renameSync(temporary, original.file);
    report.push({ file: original.file, original_existed: original.bytes !== null, backup: original.bytes === null ? null : backup });
  }
  const result = { server: name, configs: report, client_reload_required: true, model_calls_made: false };
  fs.writeFileSync(path.join(session, "client-install-report.json"), JSON.stringify(result, null, 2));
  return result;
}

if (require.main === module) {
  try {
    if (process.argv.length !== 3) throw new Error("Usage: node scripts/install_local_clients.cjs SESSION_DIRECTORY");
    console.log(JSON.stringify(install(process.argv[2]), null, 2));
  } catch (error) {
    console.error(error.message);
    process.exitCode = 1;
  }
}

module.exports = { install };
