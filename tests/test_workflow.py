import copy
import json
import time
from concurrent.futures import ThreadPoolExecutor

import pytest

from agent_knowledge.backup import backup, restore
from agent_knowledge.errors import Conflict, Denied, KnowledgeError
from agent_knowledge.host import OllamaHost
from agent_knowledge.knowledge import KnowledgeRepo, digest
from agent_knowledge.service import Identity, Service
from agent_knowledge.store import RecordStore
from conftest import accept, propose, publish


def offer_for(service, **kwargs):
    task = service.start_task("demo", "Work on storage")
    offer = service.announce(task["id"], task["epoch"], {"repository": "synthetic", "commit": "a" * 40}, {}, required_ids=["rule-1"], **kwargs)
    return task, offer


def test_end_to_end_and_fixed_snapshot(system):
    service, space, document = system
    first = publish(system)
    task, offer = offer_for(service)
    requests = []
    host = OllamaHost(service, transport=lambda payload: requests.append(payload) or {"message": {"content": "ok"}})
    loaded = host.chat(offer["id"], "synthetic-model", "Explain storage")
    assert loaded["receipt"]["request_digest"] == digest(requests[0])
    assert "atomic transactions" in json.loads(requests[0])["messages"][0]["content"]
    changed = copy.deepcopy(document)
    changed["body"] = "Replacement content."
    second = accept(service, propose(system, document=changed))
    service.publish(second["id"], "attempt-2")
    assert "atomic" in service.load_offer(offer["id"])[1][0]
    assert service.search("demo", first["candidate"], "atomic")[0]["knowledge_commit"] == first["candidate"]
    assert not service.search("demo", second["candidate"], "atomic")
    delivered = service.update_task(task["id"], task["version"], "delivered", "Published and verified")
    assert delivered["status"] == "delivered"


def test_approval_and_publication_are_distinct(system):
    service = system[0]
    proposal = propose(system)
    with pytest.raises(Denied):
        service.publish(proposal["id"], "no-review")
    proposal = service.review(proposal["id"], 1, proposal["approval_digest"], "approve", "Checked")
    with pytest.raises(Denied):
        service.publish(proposal["id"], "no-grant")
    with pytest.raises(Denied):
        service.search("demo", proposal["candidate"], "atomic")


@pytest.mark.parametrize("decision", ["reject", "narrow_scope", "request_evidence"])
def test_review_decisions_hold_publication(system, decision):
    service = system[0]
    proposal = propose(system)
    result = service.review(proposal["id"], 1, proposal["approval_digest"], decision, "More work required")
    assert result["review_status"] != "accepted"
    with pytest.raises(Conflict):
        service.grant(proposal["id"], result["version"])


def test_invalid_evidence_revokes_approval_and_propagates(system):
    service, space, document = system
    first = publish(system)
    child = copy.deepcopy(document)
    child.update(id="decision", type="decision", body="Decision depends on rule", relations=[{"type": "depends_on", "target": "rule-1", "origin": "human", "confirmed": True}])
    second = accept(service, propose(system, document=child, path="decisions/storage.md"))
    service.publish(second["id"], "second")
    pending = accept(service, propose(system, document=document))
    service.invalidate("e1", 1, "Validation environment changed")
    with pytest.raises(Conflict):
        service.publish(pending["id"], "stale")
    results = service.search("demo", second["candidate"], "")
    assert all(item["effective_validity"] == "needs_review" for item in results)
    assert set(service.impact("demo", second["candidate"], ["src/store.py"])) == {"rule-1", "decision"}
    with pytest.raises(KnowledgeError):
        offer_for(service)


def test_concurrent_proposals_and_stale_review(system):
    service, space, document = system
    first = propose(system)
    changed = copy.deepcopy(document)
    changed["body"] = "A concurrent alternative."
    second = propose(system, document=changed)
    accepted = accept(service, first)
    with pytest.raises(Conflict):
        service.review(first["id"], 1, first["approval_digest"], "approve", "Stale request")
    service.publish(first["id"], "one")
    second = accept(service, second)
    with pytest.raises(Conflict):
        service.publish(second["id"], "two")


def test_publish_crash_and_response_loss_recovery(system, monkeypatch):
    service, space, _ = system
    proposal = accept(service, propose(system))
    original = service.store.put
    def fail_receipt(kind, key, value, expected=0):
        if kind == "attempt" and expected:
            raise RuntimeError("Simulated crash after Git ref update")
        return original(kind, key, value, expected)
    monkeypatch.setattr(service.store, "put", fail_receipt)
    with pytest.raises(RuntimeError):
        service.publish(proposal["id"], "recovery")
    assert KnowledgeRepo(space["repository"]).head() == proposal["candidate"]
    restarted = Service(RecordStore(service.store.location), service.identity)
    assert restarted.publish(proposal["id"], "recovery")["state"] == "verified"
    assert restarted.publish(proposal["id"], "recovery")["state"] == "verified"
    assert restarted.space("demo")["accepted_head"] == proposal["candidate"]


def test_session_manifest_and_receipt_checks(system):
    service = system[0]
    publish(system)
    task, offer = offer_for(service)
    arguments = [offer["id"], offer["epoch"], offer["manifest_digest"], "request-hash", "receipt", offer["manifest"]]
    for position, wrong in [(1, "wrong-session"), (2, "wrong-hash"), (5, [])]:
        bad = list(arguments)
        bad[position] = wrong
        with pytest.raises(Conflict):
            service.acknowledge(*bad)
    assert service.acknowledge(*arguments) == service.acknowledge(*arguments)
    bad = list(arguments)
    bad[3] = "other-request"
    with pytest.raises(Conflict):
        service.acknowledge(*bad)
    service.restart_task(task["id"], task["version"])
    with pytest.raises(Conflict):
        service.load_offer(offer["id"])


def test_missing_corrupt_and_inapplicable_context(system):
    service, space, document = system
    document["scope"]["conditions"] = {"branch": "release"}
    publish(system)
    task = service.start_task("demo", "Wrong branch")
    with pytest.raises(KnowledgeError):
        service.announce(task["id"], task["epoch"], {"repository": "repo", "commit": "a" * 40}, {}, required_ids=["missing"])
    with pytest.raises(KnowledgeError):
        offer_for(service)
    offer = service.announce(task["id"], task["epoch"], {"repository": "repo", "commit": "a" * 40}, {"branch": "release"}, required_ids=["rule-1"])
    offer["manifest"][0]["sha256"] = "corrupt"
    service.store.put("offer", offer["id"], offer, offer["version"])
    with pytest.raises(Conflict):
        service.load_offer(offer["id"])


def test_space_scope_and_transport_isolation(system):
    service, space, document = system
    document["scope"].update(visibility="private", access=["alice"])
    proposal = publish(system)
    bob = Service(service.store, Identity("bob"))
    assert bob.search("demo", proposal["candidate"], "atomic") == []
    assert bob.impact("demo", proposal["candidate"], ["src/store.py"]) == {}
    denied = Service(service.store, Identity("outsider", operator=True))
    with pytest.raises(Denied):
        denied.search("demo", "invalid-commit", "atomic")
    with pytest.raises(Denied):
        bob.review(proposal["id"], 1, proposal["approval_digest"], "approve", "Spoof")
    with pytest.raises(Denied):
        bob.acknowledge("offer", "epoch", "hash", "request", "receipt", [])


def test_idempotency_keys_bind_inputs(system):
    service = system[0]
    task = service.start_task("demo", "title", "stable-task")
    assert service.start_task("demo", "title", "stable-task") == task
    with pytest.raises(Conflict):
        service.start_task("demo", "changed", "stable-task")
    proposal = propose(system, proposal_id="stable-proposal")
    assert propose(system, proposal_id="stable-proposal") == proposal
    with pytest.raises(Conflict):
        propose(system, path="other.md", proposal_id="stable-proposal")


def test_compare_and_swap_and_fencing(system):
    service = system[0]
    task = service.start_task("demo", "Concurrent")
    def update(title):
        try:
            return service.update_task(task["id"], 1, "in_progress", title)
        except Conflict:
            return None
    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sum(value is not None for value in pool.map(update, ["a", "b"])) == 1
    current = service.task(task["id"])
    lease = service.claim_task(task["id"], current["version"], 1)
    with pytest.raises(Conflict):
        service.update_task(task["id"], lease["version"], "delivered", fence=lease["fence"] - 1)
    lease["lease_until"] = time.time() - 1
    service.store.put("task", lease["id"], lease, lease["version"])
    current = service.task(task["id"])
    with pytest.raises(Conflict):
        service.update_task(task["id"], current["version"], "delivered", fence=lease["fence"])


def test_delete_rename_and_supersede(system):
    service, space, document = system
    first = publish(system)
    changes = [{"action": "delete", "path": "rules/storage.md"}, {"action": "upsert", "path": "rules/renamed.md", "document": document}]
    proposal = service.propose("demo", first["candidate"], changes, "Rename, preserving stable ID")
    proposal = accept(service, proposal)
    service.publish(proposal["id"], "rename")
    assert service.search("demo", proposal["candidate"], "atomic")[0]["path"] == "rules/renamed.md"
    assert service.search("demo", first["candidate"], "atomic")[0]["path"] == "rules/storage.md"
    replacement = copy.deepcopy(document)
    replacement.update(id="rule-2", relations=[{"type": "supersedes", "target": "rule-1", "origin": "human", "confirmed": True}])
    replacement_proposal = accept(service, propose(system, document=replacement, path="rules/new.md"))
    service.publish(replacement_proposal["id"], "replace")
    assert "rule-2" in service.impact("demo", replacement_proposal["candidate"], ["rule-1"])
    assert service.search("demo", replacement_proposal["candidate"], "atomic")[0]["superseded_by"] or service.search("demo", replacement_proposal["candidate"], "atomic")[1]["superseded_by"]


def test_cross_space_evidence_and_policy_changes_denied(system, tmp_path, monkeypatch):
    service, space, document = system
    service.create_space("other", str(tmp_path / "other.git"), "other-team", "other-project")
    other = service.evidence("other", "Other evidence", {"url": "https://example.invalid/check", "captured_at": "2026-11-07", "sha256": "c" * 64}, "Other project only", [])
    modified = copy.deepcopy(document)
    modified["evidence"] = [other["id"]]
    with pytest.raises(Denied):
        propose(system, document=modified)
    proposal = accept(service, propose(system))
    monkeypatch.setitem(__import__("agent_knowledge.service", fromlist=["POLICY"]).POLICY, "version", 999)
    with pytest.raises(Denied):
        service.publish(proposal["id"], "changed-policy")


def test_remote_response_loss_reconciles_before_retry(system, tmp_path, monkeypatch):
    service, space, _ = system
    repo = KnowledgeRepo(space["repository"])
    remote = KnowledgeRepo(tmp_path / "lost-remote.git")
    remote.path.mkdir()
    remote.git("init", "--bare", "--initial-branch=knowledge")
    repo.git("remote", "add", "origin", str(remote.path))
    proposal = accept(service, propose(system))
    proposal = service.grant(proposal["id"], proposal["version"], "remote:origin")
    original = KnowledgeRepo.git
    def lose_push_response(self, *args, **kwargs):
        result = original(self, *args, **kwargs)
        if args[0] == "push":
            raise KnowledgeError("Simulated response loss after successful push")
        return result
    monkeypatch.setattr(KnowledgeRepo, "git", lose_push_response)
    with pytest.raises(KnowledgeError):
        service.publish(proposal["id"], "lost-push-response")
    assert remote.head() == proposal["candidate"]
    monkeypatch.setattr(KnowledgeRepo, "git", original)
    restarted = Service(RecordStore(service.store.location), service.identity)
    assert restarted.publish(proposal["id"], "lost-push-response")["state"] == "verified"
    # Exercise a real Git receive rejection, not just baseline preflight.
    next_proposal = accept(service, propose(system))
    next_proposal = service.grant(next_proposal["id"], next_proposal["version"], "remote:origin")
    hook = remote.path / "hooks" / "pre-receive"
    hook.write_bytes(b"#!/bin/sh\nexit 1\n")
    hook.chmod(0o700)
    with pytest.raises(KnowledgeError):
        service.publish(next_proposal["id"], "receive-rejection")
    assert remote.head() == proposal["candidate"]
    assert service.store.get("attempt", "receive-rejection")["state"] == "prepared"


def test_invalidation_after_offer_and_deleted_git_object(system):
    service, space, _ = system
    proposal = publish(system)
    _, offer = offer_for(service)
    service.invalidate("e1", 1, "Check no longer holds")
    with pytest.raises(Conflict):
        service.load_offer(offer["id"])
    repo = KnowledgeRepo(space["repository"])
    blob = repo.git("rev-parse", f"{proposal['candidate']}:rules/storage.md").decode().strip()
    object_path = repo.path / "objects" / blob[:2] / blob[2:]
    object_path.chmod(0o600)
    object_path.write_bytes(b"synthetic corrupt object")
    with pytest.raises(KnowledgeError):
        service.search("demo", proposal["candidate"], "atomic")


def test_backup_restores_pending_candidates_and_rebuilds_index(system, tmp_path):
    service = system[0]
    first = publish(system)
    pending = propose(system)
    backup(service, tmp_path / "backup")
    recovered = restore(tmp_path / "backup", tmp_path / "restored")
    restarted = Service(RecordStore(recovered["state"]), service.identity)
    assert restarted.search("demo", first["candidate"], "atomic")
    repo = KnowledgeRepo(restarted.space("demo")["repository"])
    assert repo.documents(pending["candidate"])
    (tmp_path / "backup" / "state.sqlite").write_bytes(b"corrupt")
    with pytest.raises(KnowledgeError):
        restore(tmp_path / "backup", tmp_path / "bad-restore")


def test_host_failure_never_claims_loaded(system):
    service = system[0]
    publish(system)
    _, offer = offer_for(service)
    def lost_response(payload):
        raise TimeoutError("Response lost")
    with pytest.raises(KnowledgeError):
        OllamaHost(service, transport=lost_response).chat(offer["id"], "fixture", "prompt")
    assert service.store.list("receipt") == []
    assert service.store.list("host_run")[0]["state"] == "delivery_unknown"


def test_remote_push_verified_and_rejection(system, tmp_path):
    service, space, document = system
    repo = KnowledgeRepo(space["repository"])
    remote = KnowledgeRepo(tmp_path / "remote.git")
    remote.path.mkdir()
    remote.git("init", "--bare", "--initial-branch=knowledge")
    repo.git("remote", "add", "origin", str(remote.path))
    proposal = accept(service, propose(system))
    proposal = service.grant(proposal["id"], proposal["version"], "remote:origin")
    result = service.publish(proposal["id"], "remote-1")
    assert result["remote_head"] == remote.head() == proposal["candidate"]
    next_proposal = accept(service, propose(system))
    next_proposal = service.grant(next_proposal["id"], next_proposal["version"], "remote:origin")
    diverged = remote.candidate(remote.head(), [{"action": "upsert", "path": "concurrent.md", "document": dict(document, id="other")}])
    remote.publish(remote.head(), diverged)
    with pytest.raises(Conflict):
        service.publish(next_proposal["id"], "remote-2")


@pytest.mark.parametrize("path", ["../escape.md", "/absolute.md", ".git/config.md", "C:/bad.md", "bad\\path.md"])
def test_unsafe_paths_rejected(system, path):
    with pytest.raises(KnowledgeError):
        propose(system, path=path)
