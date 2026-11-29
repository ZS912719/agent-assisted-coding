"""Real transport and local execution boundaries for managed teams."""

import json
import subprocess
import sys

import pytest

from agent_knowledge.client import Client
from agent_knowledge.errors import Denied
from agent_knowledge.host import OllamaHost
from agent_knowledge.service import Identity, Service
from conftest import approved_work, managed_agent


def test_agent_transport_cannot_approve_and_requires_onboarding(system):
    operator = system[0]
    client = Client(Service(operator.store, Identity("alice", agent_id="a")), agent=True)
    with pytest.raises(Denied, match="Onboarding"):
        client.call("start_task", {"space_id": "demo", "title": "Skip onboarding"})
    assert client.call("team_status", {})["spaces"][0]["space_id"] == "demo"
    outsider = Client(Service(operator.store, Identity("outsider", agent_id="x")), agent=True)
    assert outsider.call("team_status", {})["spaces"] == []
    tools = {t["name"]: t for t in client.schemas()}
    assert len(tools) == 28
    for name in ("configure_team", "confirm_membership", "decide_work", "inspect_work", "reconcile_work"):
        assert name not in tools
        with pytest.raises(Denied):
            client.call(name, {})
    assert tools["preflight_work"]["inputSchema"]["properties"]["scope"]["type"] == "array"


def test_managed_builtin_host_requires_agent_approval_before_model_call(system):
    operator = system[0]
    task = operator.start_task("demo", "Host request")
    offer = operator.announce(task["id"], task["epoch"], {"repository": "synthetic", "commit": "a" * 40}, {})
    agent = managed_agent(operator, "a")
    calls = []
    host = OllamaHost(operator, transport=lambda payload: calls.append(payload) or {"message": {"content": "ok"}})
    with pytest.raises(Denied):
        host.chat(offer["id"], "local-model", "Validate")
    assert calls == []
    approved_work(operator, agent)
    host.service = Service(operator.store, Identity("alice", adapter=True, agent_id="a"))
    assert host.chat(offer["id"], "local-model", "Validate")["response"]["message"]["content"] == "ok"
    assert len(calls) == 1


def test_real_stdio_onboarding_approval_execution_and_cli_review(system, monkeypatch):
    operator = system[0]
    actual = Identity.local().name
    space = operator.store.get("space", "demo")
    space["members"][actual] = ["read", "write"]
    operator.store.put("space", "demo", space, space["version"])
    local_operator = Service(operator.store, Identity(actual, operator=True))
    local_operator.configure_team("demo", "Run the real stdio cycle")
    monkeypatch.setenv("AK_DATABASE_URL", operator.store.location)
    def call(name, arguments, agent_id="stdio-a"):
        messages = [{"id": 1, "method": "initialize"}, {"method": "notifications/initialized"},
                    {"id": 2, "method": "tools/call", "params": {"name": name, "arguments": arguments}}]
        result = subprocess.run([sys.executable, "-m", "agent_knowledge", "--agent-id", agent_id, "mcp"],
            input="\n".join(json.dumps(dict(m, jsonrpc="2.0")) for m in messages) + "\n",
            capture_output=True, text=True, timeout=20)
        assert result.returncode == 0, result.stderr
        replies = [json.loads(line)["result"] for line in result.stdout.splitlines()]
        assert "Ask the user" in replies[0]["instructions"]
        value = replies[1]
        return value["isError"], value["content"][0]["text"]
    assert call("start_task", {"space_id": "demo", "title": "Premature"})[0]
    error, result = call("request_membership", dict(space_id="demo", role="Developer", boundary="Source only",
                                                   scope=["src"], capabilities=["develop"]))
    assert not error
    local_operator.confirm_membership("demo", "stdio-a", json.loads(result)["input_digest"])
    error, result = call("preflight_work", dict(space_id="demo", feature_key="stdio", title="Stdio integration",
                                               scope=["src"], acceptance="End-to-end tools work"))
    assert not error
    check = json.loads(result)
    review = subprocess.run([sys.executable, "-m", "agent_knowledge", "team-review", check["id"]],
                            capture_output=True, text=True, timeout=20)
    assert review.returncode == 0 and check["input_digest"] in review.stdout
    assert call("decide_work", {})[0]
    local_operator.decide_work(check["id"], check["input_digest"], "approve", "Reviewed exact stdio request")
    error, result = call("begin_work", {"check_id": check["id"]})
    assert not error and json.loads(result)["status"] == "running"
    assert not call("start_task", {"space_id": "demo", "title": "Authorized"})[0]
    work = json.loads(result)
    managed_agent(local_operator, "stdio-b")
    error, result = call("finish_work", dict(space_id="demo", work_id=work["id"], fence=work["fence"],
        outcome="delivered", summary="Stdio task completed", artifact={"repository": "synthetic", "commit": "a" * 40},
        checks=["Real stdio calls completed"], limitations=["No provider-model calls"]))
    assert not error and json.loads(result)["record"]["current"]
    error, result = call("team_inbox", {"space_id": "demo"}, agent_id="stdio-b")
    assert not error and json.loads(result)["messages"][0]["content"]["summary"] == "Stdio task completed"
    assert call("start_task", {"space_id": "demo", "title": "After completion"})[0]
