"""Approval, duplicate prevention, durable broadcasts and readable progress records."""

from concurrent.futures import ThreadPoolExecutor
import copy
import json
from pathlib import Path

import pytest

from agent_knowledge.errors import Conflict, Denied, KnowledgeError
from agent_knowledge.knowledge import digest
from agent_knowledge.service import Identity, Service
from conftest import approved_work, managed_agent, publish, propose, accept


@pytest.fixture
def team(system):
    operator = system[0]
    a = managed_agent(operator, "a", ["src"])
    bob = Service(operator.store, Identity("bob", operator=True))
    b = managed_agent(bob, "b", ["src"])
    c = managed_agent(operator, "c", ["tests"])
    return operator, a, bob, b, c


def request(agent, key="feature", scope=None, **kwargs):
    return agent.preflight_work("demo", key, "Implement notifications", scope or ["src/mail.py"],
                                "Display the exact incoming instruction", **kwargs)


def approve(operator, check, override=""):
    return operator.decide_work(check["id"], check["input_digest"], "approve", "Reviewed full request", override)


def finish(agent, work, **kwargs):
    inputs = dict(space_id="demo", work_id=work["id"], fence=work["fence"], outcome="delivered",
                  summary="Implemented notifications; review is pending",
                  artifact={"repository": "https://example.invalid/source.git", "commit": "a" * 40},
                  checks=["Synthetic regression passed"], limitations=["No production validation"])
    inputs.update(kwargs)
    return agent.finish_work(**inputs)


def test_onboarding_and_operator_confirmation_are_required(system):
    operator = system[0]
    agent = Service(operator.store, Identity("alice", agent_id="a"))
    assert not agent.team_status("demo")["configured"]
    with pytest.raises(Denied):
        agent.request_membership("demo", "Tester", "Tests only", ["tests"], ["test"])
    operator.configure_team("demo", "Ship the project")
    member = agent.request_membership("demo", "Tester", "Only inspect tests", ["tests"], ["test"])
    with pytest.raises(Denied):
        request(agent)
    with pytest.raises(Denied):
        agent.confirm_membership("demo", "a", member["input_digest"])
    with pytest.raises(Conflict):
        operator.confirm_membership("demo", "a", "wrong")
    operator.confirm_membership("demo", "a", member["input_digest"])
    with pytest.raises(Denied):
        request(agent, scope=["tests"], capability="develop")
    with pytest.raises(Denied):
        request(agent, scope=["src"], capability="test")
    assert request(agent, scope=["tests"], capability="test")["member_digest"] == member["input_digest"]
    with pytest.raises(Denied):
        Service(operator.store, Identity("bob", agent_id="a")).team_inbox("demo")
    with pytest.raises(Denied):
        Service(operator.store, Identity("outsider")).team_status("demo")


@pytest.mark.parametrize("scope", [["../src"], ["src/../tests"], ["/src"], ["C:/src"], ["src\\file"], ["src/*"], []])
def test_scope_validation(system, scope):
    operator = system[0]
    operator.configure_team("demo", "Ship")
    agent = Service(operator.store, Identity("alice", agent_id="a"))
    with pytest.raises(KnowledgeError):
        agent.request_membership("demo", "Developer", "Source only", scope, ["develop"])


def test_external_instruction_requires_exact_human_approval(team):
    operator, a, bob, b, _ = team
    message = a.send_team_instruction("demo", "b", "dispatch-1", "feature", "Implement notifications",
                                      ["src/mail.py"], "Display the exact incoming instruction")
    assert a.send_team_instruction("demo", "b", "dispatch-1", "feature", "Implement notifications",
                                   ["src/mail.py"], "Display the exact incoming instruction")["id"] == message["id"]
    with pytest.raises(Conflict):
        a.send_team_instruction("demo", "b", "dispatch-1", "other", "Changed", ["src"], "Different")
    assert b.team_inbox("demo")["messages"][0]["title"] == message["title"]
    with pytest.raises(Denied):
        b.acknowledge_team_message("demo", message["id"])
    with pytest.raises(Denied):
        b.start_task("demo", "Receipt is not approval")
    with pytest.raises(Conflict):
        request(b, scope=["src"], message_id=message["id"])
    check = request(b, message_id=message["id"])
    assert check["inbox"][0]["acceptance"] == message["acceptance"]
    with pytest.raises(Denied):
        operator.inspect_work(check["id"])
    with pytest.raises(KnowledgeError):
        b.begin_work(check["id"])
    with pytest.raises(Denied):
        b.decide_work(check["id"], check["input_digest"], "approve", "Self approval")
    with pytest.raises(Conflict):
        bob.decide_work(check["id"], "wrong", "approve", "Wrong digest")
    approve(bob, check)
    work = b.begin_work(check["id"])
    assert work["status"] == "running"
    assert b.begin_work(check["id"])["id"] == work["id"]
    b.start_task("demo", "Authorized legacy task")
    assert b.team_inbox("demo")["messages"][0]["status"] == "running"
    with pytest.raises(Denied):
        a.renew_work("demo", work["id"], work["fence"])


def test_rejected_instruction_stays_unexecutable(team):
    _, a, bob, b, _ = team
    message = a.send_team_instruction("demo", "b", "one", "feature", "Implement notifications",
                                      ["src/mail.py"], "Display the exact incoming instruction")
    check = request(b, message_id=message["id"])
    bob.decide_work(check["id"], check["input_digest"], "reject", "Outside current priorities")
    with pytest.raises(Denied):
        b.begin_work(check["id"])
    with pytest.raises(Conflict):
        request(b, message_id=message["id"])
    assert b.team_inbox("demo")["messages"][0]["status"] == "rejected"


def test_concurrent_preflights_cannot_both_start(team):
    operator, a, bob, b, _ = team
    first, second = request(a), request(b)
    approve(operator, first)
    approve(bob, second)
    def begin(args):
        agent, check = args
        try:
            return agent.begin_work(check["id"])["status"]
        except Conflict:
            return "conflict"
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(begin, [(a, first), (b, second)]))
    assert sorted(results) == ["conflict", "running"]
    running = next(w for w in operator._team("demo")["works"].values() if w["status"] == "running")
    other, human = (b, bob) if running["agent_id"] == "a" else (a, operator)
    current = request(other)
    assert current["conflicts"][0]["id"] == running["id"]
    with pytest.raises(KnowledgeError):
        approve(human, current)
    approve(human, current, "Reviewed overlap: a separate validation implementation is intentional")
    assert other.begin_work(current["id"])["override_reason"]


def test_completion_and_broadcast_are_one_durable_idempotent_event(team, monkeypatch):
    operator, a, _, b, c = team
    check = request(a)
    approve(operator, check)
    work = a.begin_work(check["id"])
    before = operator._team("demo")
    original = a.store.put
    def fail(kind, *args, **kwargs):
        if kind == "team":
            raise RuntimeError("Simulated failed transaction")
        return original(kind, *args, **kwargs)
    monkeypatch.setattr(a.store, "put", fail)
    with pytest.raises(RuntimeError):
        finish(a, work)
    assert operator._team("demo") == before
    monkeypatch.setattr(a.store, "put", original)
    result = finish(a, work)
    assert result["record"]["current"]
    assert result["knowledge_status"] == "reported_unreviewed"
    assert finish(a, work)["id"] == result["id"]
    assert len(b.team_inbox("demo")["messages"]) == len(c.team_inbox("demo")["messages"]) == 1
    assert a.team_inbox("demo")["messages"] == []
    restarted = Service(operator.store, Identity("bob", agent_id="b"))
    notice = restarted.team_inbox("demo")["messages"][0]
    assert notice["type"] == "information" and notice["content"]["artifact"]["commit"] == "a" * 40
    restarted.acknowledge_team_message("demo", notice["id"])
    with pytest.raises(Denied):
        restarted.start_task("demo", "A notice does not authorize development")
    record = Path(result["record"]["path"]).read_text(encoding="utf-8")
    assert "Validate managed collaboration" in record and "Implemented notifications" in record
    assert "reported_unreviewed" in record and "a" * 40 in record
    assert request(b)["conflicts"][0]["status"] == "delivered"
    with operator.store.connection() as db:
        latest = json.loads(db.execute("SELECT body FROM events WHERE kind='team' ORDER BY rowid DESC LIMIT 1").fetchone()[0])
    assert latest["works"][work["id"]]["status"] == "delivered"
    assert len(latest["messages"]) == 2


def test_stale_check_knowledge_and_membership_changes(team, system):
    operator, a, _, _, _ = team
    check = request(a)
    approve(operator, check)
    publish(system)
    with pytest.raises(Conflict):
        a.begin_work(check["id"])
    check = request(a)
    approve(operator, check)
    operator.invalidate("e1", 1, "Evidence no longer valid")
    with pytest.raises(Conflict):
        a.begin_work(check["id"])
    check = request(a)
    assert check["knowledge"][0]["effective_validity"] == "needs_review"
    approve(operator, check)
    work = a.begin_work(check["id"])
    member = a.request_membership("demo", "Reviewer", "Read source only", ["src"], ["review"])
    operator.confirm_membership("demo", "a", member["input_digest"])
    with pytest.raises(Denied):
        a.start_task("demo", "Old role cannot continue")
    with pytest.raises(Conflict):
        finish(a, work)
    operator.reconcile_work("demo", work["id"], "Inspected the branch and preserved unfinished changes")
    assert request(a, capability="review")["capability"] == "review"


def test_expired_work_requires_human_reconciliation_and_fencing(team, monkeypatch):
    operator, a, _, b, _ = team
    check = request(a)
    approve(operator, check)
    work = a.begin_work(check["id"], seconds=1)
    renewed = a.renew_work("demo", work["id"], work["fence"], seconds=1)
    with pytest.raises(Conflict):
        finish(a, work)
    monkeypatch.setattr("agent_knowledge.team.time.time", lambda: renewed["lease_until"] + 1)
    with pytest.raises(Denied):
        a.start_task("demo", "Expired work")
    with pytest.raises(Conflict):
        a.renew_work("demo", work["id"], renewed["fence"])
    assert request(b)["conflicts"]
    operator.reconcile_work("demo", work["id"], "Verified original execution has stopped")
    assert not request(b)["conflicts"]


def test_markdown_failure_preserves_previous_file_and_retries(team, monkeypatch):
    operator, a, _, _, _ = team
    path = Path(a.team_status("demo")["record"]["path"])
    old = path.read_bytes()
    original = __import__("os").replace
    def fail(*args):
        raise OSError("Synthetic disk write failure")
    monkeypatch.setattr("agent_knowledge.team.os.replace", fail)
    result = operator.configure_team("demo", "Updated project goal")
    assert not result["record"]["current"]
    assert path.read_bytes() == old
    monkeypatch.setattr("agent_knowledge.team.os.replace", original)
    assert a.team_status("demo")["record"]["current"]
    assert "Updated project goal" in path.read_text(encoding="utf-8")


def test_shared_record_excludes_private_accepted_documents(team, system):
    operator, a, _, _, _ = team
    document = copy.deepcopy(system[2])
    document["body"] = "PRIVATE SENTINEL"
    document["scope"].update(visibility="private", access=["alice"])
    proposal = accept(operator, propose(system, document=document))
    result = operator.publish(proposal["id"], "private-record")
    assert result["record"]["current"]
    record = Path(a.team_status("demo")["record"]["path"]).read_text(encoding="utf-8")
    assert "PRIVATE SENTINEL" not in record
    assert request(a)["knowledge"][0]["document"]["body"] == "PRIVATE SENTINEL"


def test_record_preserves_transitive_evidence_warnings(team, system):
    operator, a, _, _, _ = team
    publish(system)
    operator.evidence("demo", "Independent check", {"url": "https://example.invalid/result", "captured_at": "test",
                        "sha256": "c" * 64}, "Synthetic", ["Synthetic"], evidence_id="e2")
    document = copy.deepcopy(system[2])
    document.update(id="derived", evidence=["e2"], relations=[{"type": "depends_on", "origin": "human", "target": "rule-1"}])
    proposal = accept(operator, propose(system, document=document, path="derived.md"))
    operator.publish(proposal["id"], "dependent")
    invalidated = operator.invalidate("e1", 1, "Dependency evidence changed")
    record = Path(invalidated["record"]["path"]).read_text(encoding="utf-8")
    assert record.count('"effective_validity": "needs_review"') == 2
