#!/usr/bin/env node
"use strict";

const { spawn } = require("node:child_process");
const { constants } = require("node:os");
const path = require("node:path");
const { findPython, invocation } = require("./runtime.cjs");

try {
  const python = findPython();
  const args = process.argv.slice(2);
  if (args.length === 1 && args[0] === "--check-runtime") {
    console.error(`Python ${python.version}. Sync coordinator runtime ready; no local execution adapter or pip install is needed.`);
  } else {
    const [command, parameters] = invocation(python, args, path.resolve(__dirname, ".."), "agent_knowledge_sync");
    const child = spawn(command, parameters, { stdio: "inherit", windowsHide: true });
    const handlers = new Map();
    for (const signal of ["SIGINT", "SIGTERM"]) {
      const handler = () => child.kill(signal);
      handlers.set(signal, handler);
      process.on(signal, handler);
    }
    child.on("error", (error) => {
      console.error(`ak-sync: ${error.message}`);
      process.exitCode = 1;
    });
    child.on("close", (code, signal) => {
      for (const [name, handler] of handlers) process.removeListener(name, handler);
      process.exitCode = code ?? (signal ? 128 + constants.signals[signal] : 1);
    });
  }
} catch (error) {
  console.error(`ak-sync: ${error.message}`);
  process.exitCode = 1;
}
