"""Check three real stdio subprocesses against one provisioned state database."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import subprocess
import uuid


def check(session_path):
    session_path = Path(session_path).resolve()
    session = json.loads(session_path.read_text(encoding="utf-8"))
    if not session["seed_published"]:
        raise ValueError("Publish the local baseline before checking shared retrieval")
    config = json.loads((session_path.parent / "mcp-config.json").read_text(encoding="utf-8"))["mcpServers"]["opt-team-knowledge"]

    def client(role):
        task_id = f"connectivity-{role}-{uuid.uuid4().hex[:10]}"
        calls = [
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": f"local-smoke-{role}", "version": "1"}}},
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
        ]
        operations = [
            ("search", {"space_id": session["space_id"], "commit": session["knowledge_commit"], "query": "", "limit": 20}),
            ("load_offer", {"offer_id": session["tasks"][role]["offer_id"]}),
            ("start_task", {"space_id": session["space_id"], "title": "Transport smoke check; no model executed", "task_id": task_id}),
            ("update_task", {"task_id": task_id, "expected": 1, "status": "delivered", "handoff": "Real subprocess connectivity only; no provider model executed"}),
        ]
        for index, (name, arguments) in enumerate(operations, 3):
            calls.append({"jsonrpc": "2.0", "id": index, "method": "tools/call", "params": {"name": name, "arguments": arguments}})
        run = subprocess.run([config["command"], *config["args"]], cwd=config["cwd"], env={**os.environ, **config["env"]},
                             input="".join(json.dumps(item) + "\n" for item in calls), capture_output=True, text=True, timeout=90)
        if run.returncode or run.stderr:
            raise RuntimeError(f"{role} transport failed: {run.stderr}")
        replies = [json.loads(line) for line in run.stdout.splitlines()]
        if len(replies) != 6 or any("error" in reply or reply["result"].get("isError") for reply in replies):
            raise RuntimeError(f"{role} MCP call failed: {replies}")
        tools = {tool["name"]: tool for tool in replies[1]["result"]["tools"]}
        if {"review", "grant", "publish", "acknowledge"} & tools.keys():
            raise RuntimeError("Operator or adapter tools were exposed")
        if tools["evidence"]["inputSchema"]["properties"]["reference"]["type"] != "object":
            raise RuntimeError("Evidence reference has the wrong MCP schema")
        documents = json.loads(replies[2]["result"]["content"][0]["text"])
        offer, _ = json.loads(replies[3]["result"]["content"][0]["text"])
        if {item["document"]["id"] for item in documents} != set(session["required_ids"]):
            raise RuntimeError("Required baseline documents differ")
        if offer["knowledge_commit"] != session["knowledge_commit"]:
            raise RuntimeError("Knowledge snapshot mismatch")
        (session_path.parent / f"mcp-smoke-{role}.json").write_text(json.dumps({"requests": calls, "responses": replies}, ensure_ascii=False, indent=2), encoding="utf-8")
        return {"role": role, "knowledge_commit": offer["knowledge_commit"], "manifest_digest": offer["manifest_digest"],
                "documents": {item["document"]["id"]: item["sha256"] for item in documents}, "tool_count": len(tools), "write_task": task_id}

    with ThreadPoolExecutor(max_workers=3) as pool:
        results = list(pool.map(client, ["coordinator", "antigravity", "deepseek"]))
    if any(item["documents"] != results[0]["documents"] or item["manifest_digest"] != results[0]["manifest_digest"] for item in results):
        raise RuntimeError("Clients received different baseline bytes")
    report = {"passed": True, "provider_models_executed": False, "clients": results}
    (session_path.parent / "mcp-smoke-report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("session")
    print(json.dumps(check(parser.parse_args().session), indent=2))
