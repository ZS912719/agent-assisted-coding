"""Exercise actual HTTP requests, identity boundaries and TLS client handoff."""

import http.client
import json
import shutil
import ssl
import subprocess
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from agent_knowledge.errors import KnowledgeError
from agent_knowledge.remote import MAX_BODY, PROTOCOL, RemoteEndpoint, create_server, load_server, prepare
from agent_knowledge.service import Identity, Service
from conftest import accept, propose, publish


TOKEN = "test-token-" + "a" * 32


@pytest.fixture
def endpoint(system):
    service, _, _ = system
    return RemoteEndpoint(Service(service.store, Identity("bob")), "demo", "test-host")


@pytest.fixture
def running(endpoint):
    with create_server(endpoint, TOKEN, port=0) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield server
        finally:
            server.shutdown()
            thread.join(timeout=5)


def request(server, method="tools/list", params=None, *, headers=None, data=None, verb="POST", path="/mcp"):
    message = {"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}}
    body = json.dumps(message) if data is None else data
    values = {"Authorization": "Bearer " + TOKEN, "Content-Type": "application/json",
              "Accept": "application/json, text/event-stream", "MCP-Protocol-Version": PROTOCOL}
    values.update(headers or {})
    connection = http.client.HTTPConnection(*server.server_address, timeout=5)
    try:
        connection.request(verb, path, body=body, headers=values)
        response = connection.getresponse()
        payload = response.read()
        return response.status, json.loads(payload) if payload else None
    finally:
        connection.close()


def test_http_discovery_identity_and_concurrent_reads(running, system):
    initialized = request(running, "initialize", {"protocolVersion": "2026-07-28"})
    assert initialized[1]["result"]["protocolVersion"] == PROTOCOL
    assert request(running, data='{"jsonrpc":"2.0","method":"notifications/initialized"}') == (202, None)
    assert {tool["name"] for tool in request(running)[1]["result"]["tools"]} == {"server_info", "search", "impact"}
    info = request(running, "tools/call", {"name": "server_info", "arguments": {}})[1]["result"]
    assert json.loads(info["content"][0]["text"])["principal"] == "bob"
    assert "repository" not in info["content"][0]["text"]
    with ThreadPoolExecutor(max_workers=2) as pool:
        assert all(status == 200 for status, _ in pool.map(lambda _: request(running), range(4)))
    assert system[0].store.list("task") == []


@pytest.mark.parametrize("headers,status", [
    ({"Authorization": "Bearer wrong"}, 401), ({"Origin": "https://evil.example"}, 403),
    ({"Host": "evil.example"}, 403), ({"MCP-Protocol-Version": "unsupported"}, 400),
    ({"Content-Type": "text/plain"}, 415), ({"Accept": "application/json"}, 406),
    ({"Content-Length": str(MAX_BODY + 1)}, 413), ({"Content-Length": "-1"}, 400),
    ({"Transfer-Encoding": "chunked"}, 400),
])
def test_http_rejects_untrusted_requests(running, headers, status):
    assert request(running, headers=headers)[0] == status


@pytest.mark.parametrize("data", ["[]", "null", "{", '{"jsonrpc":"2.0","id":[],"method":"ping"}',
                                  '{"jsonrpc":"2.0","id":1,"method":"tools/list","params":[]}'])
def test_invalid_jsonrpc_is_contained(running, data):
    assert request(running, data=data)[0] == 400
    assert request(running)[0] == 200


def test_no_sse_no_session_and_no_browser_access(running):
    assert request(running, verb="GET")[0] == 405
    assert request(running, verb="DELETE")[0] == 405
    assert request(running, verb="OPTIONS", headers={"Origin": "null"})[0] == 403
    assert request(running, path="/mcp?token=secret")[0] == 404
    assert request(running, "resources/list")[1]["error"]["code"] == -32601


def test_remote_space_and_document_acl_and_write_denial(running, system):
    proposal = publish(system)
    arguments = {"space_id": "demo", "commit": proposal["candidate"], "query": ""}
    result = request(running, "tools/call", {"name": "search", "arguments": arguments})[1]["result"]
    assert not result["isError"]
    assert len(json.loads(result["content"][0]["text"])) == 1
    for name, arguments in [("review", {}), ("propose", {}), ("start_task", {}),
                            ("search", dict(arguments, space_id="other")),
                            ("search", dict(arguments, commit="x" * 40))]:
        result = request(running, "tools/call", {"name": name, "arguments": arguments})[1]["result"]
        assert result["isError"]
        assert system[1]["repository"] not in result["content"][0]["text"]
    service = system[0]
    space = service.space("demo")
    space["members"].pop("bob")
    service.store.put("space", "demo", space, space["version"])
    assert request(running, "tools/call", {"name": "server_info"})[1]["result"]["isError"]


def test_remote_rejects_operator_identity_and_insecure_lan(system, endpoint):
    with pytest.raises(KnowledgeError):
        RemoteEndpoint(system[0], "demo", "unsafe")
    with pytest.raises(KnowledgeError):
        RemoteEndpoint(Service(system[0].store, Identity("outsider")), "demo", "unsafe")
    with pytest.raises(KnowledgeError):
        create_server(endpoint, TOKEN, host="0.0.0.0")
    with pytest.raises(KnowledgeError):
        create_server(endpoint, "short")


def test_remote_hides_pending_and_private_documents(running, system):
    service, space, document = system
    pending = propose(system)
    result = request(running, "tools/call", {"name": "search", "arguments": {
        "space_id": "demo", "commit": pending["candidate"], "query": "",
    }})[1]["result"]
    assert result["isError"]
    document["scope"]["access"] = ["alice"]
    private = accept(service, propose(system, document=document))
    service.publish(private["id"], "private-remote-check")
    before = len(service.store.list("proposal"))
    result = request(running, "tools/call", {"name": "search", "arguments": {
        "space_id": "demo", "commit": private["candidate"], "query": "",
    }})[1]["result"]
    assert not result["isError"]
    assert json.loads(result["content"][0]["text"]) == []
    assert len(service.store.list("proposal")) == before


def test_prepare_https_and_real_node_probe(tmp_path):
    openssl = shutil.which("openssl")
    if not openssl:
        candidate = Path("C:/Program Files/Git/usr/bin/openssl.exe")
        openssl = str(candidate) if candidate.is_file() else None
    node = shutil.which("node")
    if not openssl or not node:
        pytest.skip("TLS handoff integration requires OpenSSL and Node")
    root = tmp_path / "host with spaces"
    prepared = prepare(root, "127.0.0.1", openssl=openssl)
    with pytest.raises(FileExistsError):
        prepare(root, "127.0.0.1", openssl=openssl)
    config_path = root / "host.json"
    config = json.loads(config_path.read_text())
    config["port"] = 0
    config_path.write_text(json.dumps(config))
    with load_server(prepared["config"]) as server:
        client_path = root / "client" / "harness-entry.json"
        entry = json.loads(client_path.read_text())
        entry["config"]["url"] = f"https://127.0.0.1:{server.server_port}/mcp"
        client_path.write_text(json.dumps(entry))
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            result = subprocess.run([node, str(root / "client" / "probe.cjs")], capture_output=True, text=True, timeout=30)
            assert result.returncode == 0, result.stderr
            report = json.loads(result.stdout)
            assert report["tls_verified"] and report["writes_denied"]
            assert report["instance_id"] == prepared["instance_id"]
            untrusted = ssl.create_default_context()
            connection = http.client.HTTPSConnection(*server.server_address, context=untrusted, timeout=5)
            with pytest.raises(ssl.SSLCertVerificationError):
                connection.request("GET", "/mcp")
            connection.close()
        finally:
            server.shutdown()
            thread.join(timeout=5)
    assert not (root / "client" / "server-key.pem").exists()
    assert not (root / "client" / "state.sqlite").exists()
