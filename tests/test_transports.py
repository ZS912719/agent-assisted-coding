import io
import json
import os
import subprocess
import sys
import uuid

import pytest

from agent_knowledge.client import Client
from agent_knowledge.errors import Conflict, Denied
from agent_knowledge.mcp import serve
from agent_knowledge.store import RecordStore


def test_local_identity_does_not_trust_environment(monkeypatch):
    from agent_knowledge.service import Identity
    original = Identity.local().name
    for variable in ("USER", "USERNAME", "LOGNAME"):
        monkeypatch.setenv(variable, "forged-reviewer")
    assert Identity.local().name == original


def test_mcp_initialization_tools_and_denied_review(system):
    messages = [{"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}}, {"jsonrpc": "2.0", "method": "notifications/initialized"}, {"jsonrpc": "2.0", "id": 2, "method": "tools/list"}, {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "review", "arguments": {}}}, {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "start_task", "arguments": {"space_id": "demo", "title": "MCP task"}}}]
    output = io.StringIO()
    serve(system[0], io.StringIO("\n".join(json.dumps(item) for item in messages)), output)
    replies = [json.loads(line) for line in output.getvalue().splitlines()]
    assert replies[0]["result"]["protocolVersion"] == "2025-06-18"
    assert "review" not in {tool["name"] for tool in replies[1]["result"]["tools"]}
    assert replies[2]["result"]["isError"]
    assert replies[3]["result"]["isError"]
    assert "Onboarding required" in replies[3]["result"]["content"][0]["text"]


def test_cli_runs_as_real_subprocess(tmp_path):
    result = subprocess.run([sys.executable, "-m", "agent_knowledge", "--state", str(tmp_path / "state.sqlite"), "methods"], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert "search" in {method["name"] for method in json.loads(result.stdout)}


@pytest.mark.parametrize("backend", ["sqlite", "postgres"])
def test_storage_contract(tmp_path, backend):
    if backend == "postgres":
        location = os.environ.get("AK_TEST_POSTGRES")
        if not location:
            pytest.skip("No isolated PostgreSQL DSN supplied; compatibility is unverified")
    else:
        location = tmp_path / "contract.sqlite"
    store = RecordStore(location)
    key = str(uuid.uuid4())
    first = store.put("contract", key, {"unicode": "知识"})
    assert first["version"] == 1
    assert store.put("contract", key, {"unicode": "updated"}, 1)["version"] == 2
    with pytest.raises(Conflict):
        store.put("contract", key, {}, 1)
    with pytest.raises(Conflict):
        store.put("contract", key, {})


def test_postgres_workflow_when_available(tmp_path):
    location = os.environ.get("AK_TEST_POSTGRES")
    if not location:
        pytest.skip("No PostgreSQL instance: complete workflow remains unverified on this backend")
    from agent_knowledge.service import Identity, Service
    service = Service(RecordStore(location), Identity("isolated-pg-test", operator=True))
    key = "pg-" + uuid.uuid4().hex
    space = service.create_space(key, str(tmp_path / "pg.git"), "test-team", "test-project")
    task = service.start_task(key, "PostgreSQL task", key)
    assert service.start_task(key, "PostgreSQL task", key) == task
    assert service.update_task(task["id"], 1, "delivered")["version"] == 2
    assert service.search(key, space["accepted_head"], "") == []
