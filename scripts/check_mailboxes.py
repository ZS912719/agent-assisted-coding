"""Fresh no-model deployment and real stdio mailbox discovery/call check."""

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from agent_knowledge.coordinator import preflight, write_json
from agent_knowledge.scheduler import Scheduler
from agent_knowledge.service import Identity, Service
from agent_knowledge.store import RecordStore


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--destination", required=True)
    args = parser.parse_args()
    root = Path(args.destination).resolve()
    root.mkdir(parents=True, exist_ok=False)
    source = root / "source"
    source.mkdir()
    (source / "audit.txt").write_text("Local no-model mailbox transport fixture.\n", encoding="utf-8")
    for command in (["git", "init", str(source)], ["git", "-C", str(source), "add", "audit.txt"],
                    ["git", "-C", str(source), "-c", "user.name=Fixture", "-c", "user.email=fixture@localhost",
                     "commit", "-m", "chore: create isolated audit source"]):
        subprocess.run(command, check=True, capture_output=True)
    state = root / "state.sqlite"
    service = Service(RecordStore(state), Identity.local(operator=True))
    service.create_space("mailbox-smoke", str(root / "knowledge.git"), "local", "audit")
    config = dict(state=str(state), source=str(source), space_id="mailbox-smoke",
                  task="Read-only audit of audit.txt; pending proposal only. Do not publish.",
                  max_rounds=2, author_timeout=90, reviewer_timeout=90, total_timeout=360,
                  author=dict(kind="deepseek", command=["dsh"], cwd=str(source)),
                  reviewer=dict(kind="antigravity", command=["agy"], cwd=str(source)))
    write_json(root / "config.json", config)
    scheduler = Scheduler.create(root / "run", config)
    write_json(root / "dry-run.json", scheduler.run(once=True, dry_run=True))
    checks = preflight(config)
    write_json(root / "preflight.json", checks)
    message = scheduler.record["messages"][0]
    requests = [{"jsonrpc": "2.0", "id": 1, "method": "initialize"},
                {"jsonrpc": "2.0", "method": "notifications/initialized"},
                {"jsonrpc": "2.0", "id": 2, "method": "tools/list"}]
    calls = [("send_message", dict(run_id=scheduler.run_id, **scheduler.record["instruction"])),
             ("list_mailbox", dict(run_id=scheduler.run_id, recipient_role="deepseek")),
             ("get_message", dict(run_id=scheduler.run_id, message_id=message["message_id"]))]
    for index, (name, arguments) in enumerate(calls, 3):
        requests.append(dict(jsonrpc="2.0", id=index, method="tools/call", params=dict(name=name, arguments=arguments)))
    result = subprocess.run([sys.executable, "-m", "agent_knowledge", "--state", str(state), "mcp"],
                            input="\n".join(json.dumps(r) for r in requests) + "\n", text=True,
                            capture_output=True, timeout=30, env=dict(os.environ, AK_DATABASE_URL=str(state)),
                            cwd=Path(__file__).resolve().parents[1])
    if result.returncode:
        raise RuntimeError("stdio MCP failed")
    replies = [json.loads(line) for line in result.stdout.splitlines()]
    write_json(root / "mcp-transcript.json", replies)
    if any(r["result"].get("isError") for r in replies[2:]):
        raise RuntimeError("Mailbox tool call failed")
    tools = {t["name"] for t in replies[1]["result"]["tools"]}
    if not {"send_message", "list_mailbox", "get_message"} <= tools or "review" in tools:
        raise RuntimeError("Unexpected tool exposure")
    report = dict(real_model_calls=0, real_rounds=0, stdio_tools=len(tools),
                  new_tools_called=[c[0] for c in calls], dry_run=True,
                  client_preflight=checks, pending_messages=1,
                  model_smoke="blocked" if not all(c["available"] for c in checks.values()) else "not_requested_by_this_no_model_check")
    write_json(root / "report.json", report)
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
