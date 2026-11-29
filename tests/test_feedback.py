"""Advisory feedback preserves candidate binding, history and transport boundaries."""

import copy
import json
import subprocess
import sys

import pytest

from agent_knowledge.client import Client
from agent_knowledge.errors import Conflict, Denied, KnowledgeError
from agent_knowledge.service import Identity, Service
from conftest import approved_work, managed_agent, propose


def arguments(proposal, key="f1", **changes):
    return dict(feedback_id=key, proposal_id=proposal["id"], candidate_commit=proposal["candidate"],
                approval_digest=proposal["approval_digest"], recommendation="request_changes",
                issues=[dict(issue_id="count", location="note.md:1", problem="Wrong count", impact="Incorrect knowledge",
                             suggested_fix="Recount", evidence_refs=["e1"])], limitations=["Synthetic"], **changes)


def test_feedback_idempotency_corrections_and_author_read(system):
    service = system[0]
    proposal = propose(system)
    agent = managed_agent(service)
    approved_work(service, agent)
    client = Client(agent, agent=True)
    args = arguments(proposal)
    first = client.call("submit_feedback", args)
    assert first == client.call("submit_feedback", args)
    with pytest.raises(Conflict):
        client.call("submit_feedback", dict(args, recommendation="accept"))
    second = client.call("submit_feedback", dict(args, feedback_id="f2", supersedes="f1", recommendation="accept", issues=[]))
    records = client.call("get_feedback", {"proposal_id": proposal["id"]})["feedback"]
    assert [(item["superseded"], item["effective"]) for item in records] == [(True, False), (False, True)]
    assert second["caller"] == "alice" and second["created_at"]
    assert service.store.get("feedback", "f1") == first
    assert service.proposal(proposal["id"])["review_status"] == "pending"
    assert service.proposal(proposal["id"])["publication_status"] == "pending"
    assert "grant" not in service.proposal(proposal["id"])
    with pytest.raises(Conflict):
        client.call("submit_feedback", dict(args, feedback_id="f3", supersedes="f1"))
    with pytest.raises(Denied):
        client.call("review", {})


def test_permissions_binding_staleness_and_schema(system):
    service, space, doc = system
    proposal = propose(system)
    args = arguments(proposal)
    for identity in (Identity("bob"), Identity("outsider", operator=True)):
        other = Service(service.store, identity)
        with pytest.raises(Denied):
            other.submit_feedback(**args)
        with pytest.raises(Denied):
            other.get_feedback(proposal["id"])
    for field in ("candidate_commit", "approval_digest"):
        with pytest.raises(Conflict):
            service.submit_feedback(**dict(args, **{field: "0" * 64}))
    service.submit_feedback(**args)
    replacement = copy.deepcopy(doc)
    replacement["body"] = "New candidate"
    revised = propose(system, document=replacement)
    assert service.get_feedback(revised["id"])["feedback"] == []
    with pytest.raises(Denied):
        service.submit_feedback(**dict(arguments(revised, "f2"), supersedes="f1"))
    service.invalidate("e1", 1, "Changed evidence")
    assert not service.get_feedback(proposal["id"])["feedback"][0]["effective"]
    with pytest.raises(Conflict):
        service.submit_feedback(**arguments(proposal, "fresh"))
    schema = next(t for t in Client(service, True).schemas() if t["name"] == "submit_feedback")["inputSchema"]
    assert schema["properties"]["issues"]["items"]["required"] == ["issue_id", "location", "problem", "impact", "suggested_fix", "evidence_refs"]
    assert "supersedes" not in schema["required"]


@pytest.mark.parametrize("change", [{"issues": {}}, {"issues": [{}]}, {"limitations": "bad"}, {"recommendation": "approve"}, {"issues": []}])
def test_bad_feedback_rejected(system, change):
    with pytest.raises(KnowledgeError):
        system[0].submit_feedback(**dict(arguments(propose(system)), **change))


def test_real_stdio_discovery_feedback_and_operator_denial(system, monkeypatch):
    service, space, doc = system
    # The actual subprocess derives OS identity rather than trusting a request field.
    actual = Identity.local().name
    current = service.store.get("space", "demo")
    current["members"][actual] = ["read", "write"]
    service.store.put("space", "demo", current, current["version"])
    doc["scope"]["access"].append(actual)
    local = Service(service.store, Identity.local())
    proposal = local.propose("demo", space["accepted_head"], [{"action": "upsert", "path": "note.md", "document": doc}], "stdio check")
    operator = Service(service.store, Identity(actual, operator=True))
    agent = managed_agent(operator)
    approved_work(operator, agent)
    monkeypatch.setenv("AK_AGENT_ID", "writer")
    messages = [{"id": 1, "method": "initialize"}, {"method": "notifications/initialized"},
                {"id": 2, "method": "tools/list"}]
    for name, args in [("submit_feedback", arguments(proposal)), ("get_feedback", {"proposal_id": proposal["id"]}),
                       ("review", {}), ("grant", {}), ("publish", {}), ("invalidate", {})]:
        messages.append({"id": len(messages) + 1, "method": "tools/call", "params": {"name": name, "arguments": args}})
    monkeypatch.delenv("AK_DATABASE_URL", raising=False)
    process = subprocess.run([sys.executable, "-m", "agent_knowledge", "--state", service.store.location, "mcp"],
                             input="\n".join(json.dumps(dict(m, jsonrpc="2.0")) for m in messages), capture_output=True, text=True)
    assert process.returncode == 0, process.stderr
    replies = [json.loads(line)["result"] for line in process.stdout.splitlines()]
    assert {"submit_feedback", "get_feedback"} <= {item["name"] for item in replies[1]["tools"]}
    assert not replies[2]["isError"] and not replies[3]["isError"]
    assert json.loads(replies[3]["content"][0]["text"])["feedback"][0]["effective"]
    assert all(reply["isError"] for reply in replies[4:])
