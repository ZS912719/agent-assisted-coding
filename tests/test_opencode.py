"""Configuration generation and real stdio work without OpenCode or provider calls."""

import json
import os
import subprocess
import sys

import pytest

from agent_knowledge.errors import KnowledgeError
from agent_knowledge.opencode import build_config
from agent_knowledge.service import Identity, Service
from conftest import managed_agent


@pytest.mark.parametrize("version", [1, 2])
def test_generated_launcher_is_portable_and_pins_state_and_agent(tmp_path, version):
    state = tmp_path / "state with spaces 检查" / "team.sqlite"
    config = build_config(str(state), "opencode-a", config_version=version)
    server = config["mcp"]["team-knowledge"] if version == 1 else config["mcp"]["servers"]["team-knowledge"]
    assert not state.parent.exists()
    if version == 1:
        assert server["enabled"] is True
    else:
        assert server["disabled"] is False and server["codemode"] is False
    messages = [{"jsonrpc": "2.0", "id": 1, "method": "initialize"},
                {"jsonrpc": "2.0", "method": "notifications/initialized"},
                {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
                {"jsonrpc": "2.0", "id": 3, "method": "tools/call",
                 "params": {"name": "team_status", "arguments": {}}}]
    process = subprocess.run(server["command"], cwd=tmp_path,
        env=dict(os.environ, AK_DATABASE_URL=str(tmp_path / "wrong.sqlite"), AK_AGENT_ID="wrong")
            | server["environment"],
        input="\n".join(json.dumps(m) for m in messages) + "\n",
        encoding="utf-8", capture_output=True, timeout=20)
    assert process.returncode == 0, process.stderr
    replies = [json.loads(line)["result"] for line in process.stdout.splitlines()]
    assert len(replies[1]["tools"]) == 28
    assert "team_inbox" in {t["name"] for t in replies[1]["tools"]}
    assert json.loads(replies[2]["content"][0]["text"])["agent_id"] == "opencode-a"
    assert state.exists() and not (tmp_path / "wrong.sqlite").exists()


def test_config_cli_never_creates_database_or_changes_host_settings(tmp_path):
    state = tmp_path / "absent" / "team.sqlite"
    result = subprocess.run([sys.executable, "-m", "agent_knowledge", "--state", str(state),
                             "--agent-id", "opencode-a", "opencode-config"],
                            capture_output=True, encoding="utf-8", timeout=20,
                            env=dict(os.environ, AK_DATABASE_URL="must-not-be-used.sqlite"))
    assert result.returncode == 0, result.stderr
    server = json.loads(result.stdout)["mcp"]["servers"]["team-knowledge"]
    assert server["environment"]["AK_DATABASE_URL"] == str(state.resolve())
    assert not state.parent.exists()


def test_opencode_inbox_receives_instructions_without_execution_authority(system, tmp_path):
    operator = system[0]
    actual = Identity.local(operator=True)
    space = operator.store.get("space", "demo")
    space["members"][actual.name] = ["read", "write"]
    operator.store.put("space", "demo", space, space["version"])
    operator = Service(operator.store, actual)
    sender = managed_agent(operator, "sender")
    managed_agent(operator, "opencode-a")
    managed_agent(operator, "opencode-b")
    instruction = sender.send_team_instruction("demo", "opencode-a", "audit-1", "audit",
                                               "Inspect src only", ["src"], "Return evidence")
    assert instruction["status"] == "awaiting_approval"
    def inbox(agent_id):
        server = build_config(operator.store.location, agent_id)["mcp"]["servers"]["team-knowledge"]
        requests = [{"id": 1, "method": "initialize"},
                    {"method": "notifications/initialized"},
                    {"id": 2, "method": "tools/call", "params": {"name": "team_inbox", "arguments": {"space_id": "demo"}}},
                    {"id": 3, "method": "tools/call", "params": {"name": "start_task", "arguments": {"space_id": "demo", "title": "Unapproved work"}}}]
        process = subprocess.run(server["command"], cwd=tmp_path, env=dict(os.environ) | server["environment"],
            input="\n".join(json.dumps(dict(r, jsonrpc="2.0")) for r in requests) + "\n",
            encoding="utf-8", capture_output=True, timeout=20)
        assert process.returncode == 0, process.stderr
        replies = [json.loads(line)["result"] for line in process.stdout.splitlines()]
        assert not replies[1]["isError"] and replies[2]["isError"]
        return json.loads(replies[1]["content"][0]["text"])["messages"]
    messages = inbox("opencode-a")
    assert len(messages) == 1 and messages[0]["id"] == instruction["id"]
    assert inbox("opencode-b") == []


@pytest.mark.parametrize("kwargs", [dict(agent_id=None), dict(agent_id="../bad"),
    dict(server_name="bad name"), dict(state="postgresql://private"), dict(state=""),
    dict(config_version=3), dict(config_version=True)])
def test_invalid_configuration_is_rejected_without_side_effects(kwargs):
    values = dict(state="unused.sqlite", agent_id="opencode-a")
    values.update(kwargs)
    with pytest.raises(KnowledgeError):
        build_config(**values)
