"""Focused interface and legacy data protections, without real GitHub writes."""

import importlib.util
import json
import os
import tempfile
from pathlib import Path
from types import SimpleNamespace

import pytest

from agent_knowledge import commands
from agent_knowledge_github import ProgressService, GitHubError, compute_task_digest
from agent_knowledge_sync import SyncQueueStore, SyncCoordinator
from test_sync_coordinator import FakeSyncAPI


@pytest.fixture
def tmp_path():
    temporary_root = Path(__file__).resolve().parents[1] / ".local"
    temporary_root.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="cli-", dir=temporary_root) as directory:
        yield Path(directory)


def snapshot(path):
    return {str(p.relative_to(path)): p.read_bytes() for p in path.rglob("*") if p.is_file()}


def queue_fixture(path):
    store = SyncQueueStore(path)
    api = FakeSyncAPI()
    coordinator = SyncCoordinator(store, ProgressService("owner/repo", api=api, allow_writes=True))
    coordinator.enqueue_progress_intent("request-old", "owner/repo", 12,
        compute_task_digest(api.issue), "in_progress", "worker", "device", "Old progress")
    return store, api


@pytest.mark.parametrize("words", [["methods"], ["call", "get_task"], ["mcp"], ["github"], ["sync", "reconcile"]])
def test_generic_and_legacy_actions_are_not_registered(words):
    with pytest.raises(SystemExit) as error:
        commands.parser().parse_args(["--repo", "owner/repo", *words])
    assert error.value.code == 2


def test_no_legacy_module_or_mcp_exports():
    for module in ("agent_knowledge.cli", "agent_knowledge.github_tasks", "agent_knowledge.mcp",
                   "agent_knowledge._compat", "agent_knowledge_contracts.mcp",
                   "agent_knowledge_github.cli", "agent_knowledge_sync.cli", "agent_knowledge.overlap_report"):
        assert importlib.util.find_spec(module) is None, module
    from agent_knowledge_contracts import __all__
    assert "serve_client" not in __all__
    assert not hasattr(ProgressService, "schemas") and not hasattr(ProgressService, "call")


def test_unsupported_active_host_stops_before_rest_access(monkeypatch, capsys):
    monkeypatch.setenv("GH_HOST", "github.enterprise.test")
    api = SimpleNamespace(token="", request=lambda *a: pytest.fail("must not redirect the task to github.com"))
    assert commands.main(["--repo", "owner/repo", "progress", "inspect", "--issue", "1"], api=api) == 2
    assert json.loads(capsys.readouterr().out)["outcome"] == "invalid_input"


def test_legacy_queue_read_is_byte_preserving_and_offline(tmp_path, capsys):
    store, api = queue_fixture(tmp_path / "sync")
    before = snapshot(store.sync_dir)
    api.request = lambda *a, **k: pytest.fail("status must not contact GitHub")
    assert commands.main(["--repo", "owner/repo", "--sync-dir", str(store.sync_dir), "sync", "status"], api=api) == 0
    assert snapshot(store.sync_dir) == before
    assert not store.sync_dir.with_name("sync.backups").exists()
    assert "pending_sync" in capsys.readouterr().out


def test_backup_keeps_old_operation_digest_sequence_and_exact_bytes(tmp_path):
    store, _ = queue_fixture(tmp_path / "sync")
    before = snapshot(store.sync_dir)
    backup = store.backup_before_write()
    assert snapshot(backup) == before == snapshot(store.sync_dir)
    original = store.list_records()[0]
    assert original["receipt"]["operation_id"] and original["sequence"] == 1
    assert original["receipt"]["contract_version"] == "1.0"




def test_new_enqueue_preserves_old_queue_in_backup(tmp_path, capsys):
    store, api = queue_fixture(tmp_path / "sync")
    before = snapshot(store.sync_dir)
    request = tmp_path / "intent.json"
    request.write_text(json.dumps({"request_id": "new-request", "issue_number": 12,
        "expected_task_digest": compute_task_digest(api.issue), "intended_state": "blocked",
        "worker": "worker", "device": "device", "summary": "Waiting for input"}))
    assert commands.main(["--repo", "owner/repo", "--sync-dir", str(store.sync_dir),
                          "sync", "enqueue", "--input", str(request)], api=api) == 0
    backup = next(store.sync_dir.with_name("sync.backups").iterdir())
    assert snapshot(backup) == before
    assert len(store.list_records()) == 2
    assert store.list_records()[0]["receipt"]["operation_id"] == json.loads(next(v for k,v in before.items() if k.startswith("items")))["receipt"]["operation_id"]


@pytest.mark.parametrize("corruption", ["unknown_version", "broken_json", "unrelated_directory"])
def test_unknown_data_stops_without_backups_or_modification(tmp_path, corruption, capsys):
    store, api = queue_fixture(tmp_path / "sync")
    path = next(store.items_dir.glob("*.json"))
    if corruption == "unknown_version":
        record = json.loads(path.read_text())
        record["receipt"]["contract_version"] = "99.0"
        path.write_text(json.dumps(record))
    elif corruption == "broken_json":
        path.write_text("{")
    else:
        (store.sync_dir / "private-draft.md").write_text("Preserve me")
    before = snapshot(store.sync_dir)
    api.request = lambda *a, **k: pytest.fail("unknown data must stop before remote access")
    assert commands.main(["--repo", "owner/repo", "--sync-dir", str(store.sync_dir), "sync", "run"], api=api) == 2
    assert snapshot(store.sync_dir) == before
    assert not store.sync_dir.with_name("sync.backups").exists()


def test_write_identity_mismatch_stops_before_publication(monkeypatch):
    api = SimpleNamespace(request=lambda *args: {"login": "rest-user"})
    monkeypatch.setattr(commands.subprocess, "run", lambda *a, **k: SimpleNamespace(returncode=0, stdout="gh-user\n"))
    with pytest.raises(GitHubError, match="identities differ"):
        commands.verify_write_identity(api, "owner/repo")


def test_write_identity_and_repository_are_verified(monkeypatch):
    requests = []
    def request(method, path):
        requests.append((method, path))
        return {"login": "gh-user"} if path == "/user" else {"full_name": "owner/repo"}
    monkeypatch.setattr(commands.subprocess, "run", lambda *a, **k: SimpleNamespace(returncode=0, stdout="gh-user\n"))
    commands.verify_write_identity(SimpleNamespace(request=request), "owner/repo")
    assert requests == [("GET", "/user"), ("GET", "/repos/owner/repo")]


def test_uncertain_publication_returns_reconciliation_status(tmp_path, monkeypatch, capsys):
    payload = tmp_path / "progress.json"
    payload.write_text(json.dumps({"issue": 1, "status": "in_progress", "worker": "worker", "device": "device", "summary": "Working"}))
    api = SimpleNamespace(token="private-secret")
    monkeypatch.setattr(commands, "verify_write_identity", lambda *args: None)
    def uncertain(*args, **kwargs):
        raise GitHubError("write uncertain private-secret", code="uncertain_write")
    monkeypatch.setattr(ProgressService, "report_progress", uncertain)
    assert commands.main(["--repo", "owner/repo", "--allow-writes", "progress", "publish", "--input", str(payload)], api=api) == 3
    result = capsys.readouterr()
    assert json.loads(result.out)["requires_human_action"]
    assert "private-secret" not in result.err


def test_legacy_progress_receipts_are_backed_up_before_replacement(tmp_path):
    receipts = tmp_path / "receipts"
    receipts.mkdir()
    (receipts / "owner--repo-1.json").write_text(json.dumps({"repository": "owner/repo", "issue": 1, "digest": "old", "operation_id": "old-op"}))
    before = snapshot(receipts)
    commands.backup_receipts(receipts)
    backup = next((tmp_path / "receipts.backups").iterdir())
    assert snapshot(backup) == snapshot(receipts) == before


def test_exit_codes_distinguish_terminal_duplicate_and_incomplete():
    assert commands.outcome_exit_code({"outcome": "rejected_duplicate", "changed": False}) == 0
    assert commands.outcome_exit_code({"status": "incomplete"}) == 3
    assert commands.outcome_exit_code({"human_action_required": ["old-sync"]}) == 3
    assert commands.outcome_exit_code({"proposals": [{"requires_human_action": True}]}) == 3
    assert commands.outcome_exit_code({"receipt_warning": "Remote write succeeded; local receipt failed"}) == 3


def test_empty_proposal_check_returns_json_object_without_network(tmp_path, capsys):
    api = SimpleNamespace(token="", request=lambda *a: pytest.fail("empty proposals need no remote request"))
    assert commands.main(["--repo", "owner/repo", "--sync-dir", str(tmp_path / "empty"),
                          "knowledge", "proposal", "check"], api=api) == 0
    assert json.loads(capsys.readouterr().out) == {"proposals": []}


def test_state_lookup_rejects_traversal_and_mismatched_file_identity(tmp_path):
    store, _ = queue_fixture(tmp_path / "sync")
    outside = tmp_path / "outside.json"
    outside.write_text('{"private":"do not read"}')
    with pytest.raises(ValueError, match="identifier"):
        store.get_record("../../outside")
    if os.name == "nt":
        with pytest.raises(ValueError, match="alternate data stream"):
            store.get_record("sync:stream")
    record_path = next(store.items_dir.glob("*.json"))
    record_path.rename(store.items_dir / "different-id.json")
    before = snapshot(store.sync_dir)
    with pytest.raises(ValueError, match="filename and identity"):
        store.validate_existing()
    assert snapshot(store.sync_dir) == before


def test_offline_proposal_check_returns_exit_code_3(tmp_path, capsys):
    assert commands.outcome_exit_code({"proposals": [{"proposal_id": "p-1", "status": "unavailable_offline", "requires_human_action": False}]}) == 3
    sync_dir = tmp_path / "sync"
    proposal = {
        "contract_type": "knowledge-proposal",
        "contract_version": "1.0",
        "proposal_id": "prop-offline-1",
        "repository": "owner/repo",
        "knowledge_branch": "team-knowledge-vault",
        "base_knowledge_commit": "a" * 40,
        "linked_task": {"issue_number": 1, "pr_number": None, "source_commit": "b" * 40},
        "proposer": {"worker_id": "worker-1", "device_id": "dev-1"},
        "documents": [{"path": "topics/note.md", "operation": "add", "sha256": "sha256:" + "c" * 64, "byte_length": 10}],
        "evidence_refs": ["commit:" + "b" * 40],
        "summary": "Offline check test",
        "requires_human_approval": True,
        "created_at": "2026-12-10T00:00:00Z",
    }
    proposal_file = tmp_path / "proposal.json"
    proposal_file.write_text(json.dumps(proposal), encoding="utf-8")
    offline_api = SimpleNamespace(token="", request=lambda *a, **k: (_ for _ in ()).throw(GitHubError("offline", code="unavailable_offline")))
    assert commands.main(["--repo", "owner/repo", "--sync-dir", str(sync_dir), "knowledge", "proposal", "queue", "--input", str(proposal_file)], api=offline_api) == 0
    capsys.readouterr()
    assert commands.main(["--repo", "owner/repo", "--sync-dir", str(sync_dir), "knowledge", "proposal", "check"], api=offline_api) == 3
    out = json.loads(capsys.readouterr().out)
    assert out["proposals"][0]["status"] == "unavailable_offline"


def test_invalid_publish_payload_stops_before_identity_check_and_backup(tmp_path, monkeypatch):
    receipts = tmp_path / "receipts"
    receipts.mkdir()
    (receipts / "owner--repo-1.json").write_text(json.dumps({"repository": "owner/repo", "issue": 1, "digest": "old"}))
    bad_payload = tmp_path / "bad.json"
    bad_payload.write_text(json.dumps({"issue": 1, "status": "bogus_status", "worker": "w1", "device": "d1", "summary": "Bad"}))
    monkeypatch.setattr(commands, "verify_write_identity", lambda *a: pytest.fail("invalid payload must stop before identity check"))
    api = SimpleNamespace(token="", request=lambda *a, **k: pytest.fail("invalid payload must stop before REST access"))
    assert commands.main(["--repo", "owner/repo", "--allow-writes", "--receipts-dir", str(receipts),
                          "progress", "publish", "--input", str(bad_payload)], api=api) == 2
    assert not (tmp_path / "receipts.backups").exists()


@pytest.mark.parametrize("corruption", ["non_json_in_items", "subdir_in_proposals", "items_is_file", "non_dict_sequence"])
def test_queue_layout_and_sequence_type_corruption_stop_without_mutation(tmp_path, corruption):
    store, api = queue_fixture(tmp_path / "sync")
    if corruption == "non_json_in_items":
        (store.items_dir / "notes.txt").write_text("do not touch", encoding="utf-8")
    elif corruption == "subdir_in_proposals":
        (store.proposals_dir / "nested").mkdir(parents=True)
    elif corruption == "items_is_file":
        for p in list(store.items_dir.iterdir()):
            p.unlink()
        store.items_dir.rmdir()
        store.items_dir.write_text("not a directory", encoding="utf-8")
    else:
        store.sequence_file.write_text("[]", encoding="utf-8")
    before = snapshot(store.sync_dir)
    api.request = lambda *a, **k: pytest.fail("corrupt queue layout must stop before remote access")
    assert commands.main(["--repo", "owner/repo", "--sync-dir", str(store.sync_dir), "sync", "run"], api=api) == 2
    assert snapshot(store.sync_dir) == before
    assert not store.sync_dir.with_name("sync.backups").exists()


def test_cross_repo_ingest_and_proposal_queue_stop_before_backup(tmp_path):
    store, api = queue_fixture(tmp_path / "sync")
    before = snapshot(store.sync_dir)
    handoff = tmp_path / "handoff"
    handoff.mkdir()
    receipt = {
        "contract_type": "execution-receipt",
        "contract_version": "1.0",
        "receipt_id": "exec-other-repo",
        "request_id": "req-other-repo",
        "task_ref": {"repository": "other/repo", "issue_number": 5, "task_digest": "sha256:" + "a" * 64},
        "executor": {"worker_id": "w1", "device_id": "d1"},
        "status": "completed",
        "requires_human_reconciliation": False,
        "replay_permitted": False,
        "artifacts": [],
        "knowledge_ref_used": None,
        "summary": "Wrong repo receipt",
        "finished_at": "2026-12-10T00:00:00Z",
    }
    (handoff / "exec-other-repo.json").write_text(json.dumps(receipt), encoding="utf-8")
    assert commands.main(["--repo", "owner/repo", "--sync-dir", str(store.sync_dir),
                          "sync", "ingest", "--handoff-dir", str(handoff)], api=api) == 2
    assert snapshot(store.sync_dir) == before
    assert not store.sync_dir.with_name("sync.backups").exists()

    proposal_file = tmp_path / "other-proposal.json"
    proposal_file.write_text(json.dumps({
        "contract_type": "knowledge-proposal",
        "contract_version": "1.0",
        "proposal_id": "prop-other-1",
        "repository": "other/repo",
        "knowledge_branch": "team-knowledge-vault",
        "base_knowledge_commit": "a" * 40,
        "linked_task": {"issue_number": 5, "pr_number": None, "source_commit": "b" * 40},
        "proposer": {"worker_id": "w1", "device_id": "d1"},
        "documents": [{"path": "topics/note.md", "operation": "add", "sha256": "sha256:" + "c" * 64, "byte_length": 10}],
        "evidence_refs": ["commit:" + "b" * 40],
        "summary": "Wrong repo proposal",
        "requires_human_approval": True,
        "created_at": "2026-12-10T00:00:00Z",
    }), encoding="utf-8")
    assert commands.main(["--repo", "owner/repo", "--sync-dir", str(store.sync_dir),
                          "knowledge", "proposal", "queue", "--input", str(proposal_file)], api=api) == 2
    assert snapshot(store.sync_dir) == before
    assert not store.sync_dir.with_name("sync.backups").exists()
