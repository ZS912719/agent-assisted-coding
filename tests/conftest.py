import copy

import pytest

from agent_knowledge.knowledge import KnowledgeRepo
from agent_knowledge.service import Identity, Service, now
from agent_knowledge.store import RecordStore


@pytest.fixture
def system(tmp_path):
    service = Service(RecordStore(tmp_path / "state.sqlite"), Identity("alice", operator=True, adapter=True))
    space = service.create_space("demo", str(tmp_path / "knowledge.git"), "team", "project", {"alice": ["read", "write"], "bob": ["read", "write"]})
    evidence = service.evidence("demo", "Synthetic test passed", {"repository": "synthetic", "commit": "a" * 40, "path": "tests/check.py", "sha256": "b" * 64}, "Synthetic fixture only", ["No production claim"], evidence_id="e1")
    document = {"id": "rule-1", "type": "observation", "body": "Use atomic transactions for storage.", "scope": {"team": "team", "project": "project", "visibility": "shared", "access": ["alice", "bob"], "level": "project", "conditions": {}}, "source": {"repository": "synthetic", "branch": "main", "commit": "a" * 40, "paths": ["src/store.py"], "implementation_version": "0.1"}, "evidence": [evidence["id"]], "limitations": ["Synthetic only"], "created_at": now(), "modified_at": now(), "reviewed_at": None, "relations": [], "validity": "valid"}
    return service, space, document


def propose(system, base=None, document=None, path="rules/storage.md", proposal_id=None):
    service, space, default = system
    return service.propose("demo", base or KnowledgeRepo(space["repository"]).head(), [{"action": "upsert", "path": path, "document": copy.deepcopy(document or default)}], "Record a synthetic observation", proposal_id)


def accept(service, proposal):
    proposal = service.review(proposal["id"], proposal["version"], proposal["approval_digest"], "approve", "Reviewed synthetic evidence and exact diff")
    return service.grant(proposal["id"], proposal["version"])


def publish(system):
    service = system[0]
    proposal = accept(service, propose(system))
    service.publish(proposal["id"], "attempt-1")
    return proposal


def managed_agent(operator, agent_id="writer", scope=None):
    """Provision a human-confirmed local agent for transport regression fixtures."""
    if operator._team("demo") is None:
        operator.configure_team("demo", "Validate managed collaboration")
    agent = Service(operator.store, Identity(operator.identity.name, agent_id=agent_id))
    member = agent.request_membership("demo", "Developer", "Work on the approved source paths", scope or ["*"],
                                      ["develop", "review", "test"])
    operator.confirm_membership("demo", agent_id, member["input_digest"])
    return agent


def approved_work(operator, agent, key="fixture", scope=None, **kwargs):
    check = agent.preflight_work("demo", key, "Validate the fixture", scope or ["*"], "Checks pass", **kwargs)
    operator.decide_work(check["id"], check["input_digest"], "approve", "Inspected exact fixture request")
    return agent.begin_work(check["id"])
