"""Controlled clients exercise coordination; these are not provider-model tests."""

import copy
import json
import subprocess
import sys
import time

import pytest

from agent_knowledge.coordinator import Coordinator, parse_output, preflight, run_process, validate_config
from agent_knowledge.errors import KnowledgeError
from agent_knowledge.service import Identity, Service
from test_feedback import arguments


@pytest.fixture
def run_fixture(system, tmp_path):
    service, space, document = system
    source = tmp_path / "source"
    source.mkdir()
    subprocess.run(["git", "init", str(source)], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(source), "-c", "user.name=Test", "-c", "user.email=test@localhost", "commit", "--allow-empty", "-m", "chore: fixture"], check=True, capture_output=True)
    actual = Identity.local().name
    current = service.store.get("space", "demo")
    current["members"][actual] = ["read", "write"]
    service.store.put("space", "demo", current, current["version"])
    config = {"state": service.store.location, "space_id": "demo", "source": str(source), "task": "Read-only audit",
              "author": {"kind": "deepseek", "command": ["missing-dsh"], "cwd": str(source)},
              "reviewer": {"kind": "antigravity", "command": ["missing-agy"], "cwd": str(source)}}
    coordinator = Coordinator.create(tmp_path / "run", config)
    doc = copy.deepcopy(document)
    doc["scope"]["access"].append(actual)
    doc["source"]["commit"] = coordinator.state["baseline"]["source"]["commit"]
    return coordinator, doc


def fake_client(coordinator, document, verdicts=("request_changes", "accept"), same=False, lost=False):
    def run(argv, cwd, prompt, timeout, stopped):
        phase = coordinator.state["phase"]
        if phase == "author":
            assert "--profile" in argv and "--json" in argv and "--approval-policy" in argv
        else:
            assert "--output-format" in argv and "-p" in argv
        proposal_id, feedback_id = coordinator.ids()
        service = coordinator.service
        if phase == "author":
            doc = copy.deepcopy(document)
            doc["body"] = "Audited version " + ("1" if same else str(coordinator.state["round"]))
            service.propose("demo", coordinator.state["baseline"]["knowledge"], [{"action": "upsert", "path": "audit.md", "document": doc}], "Audit", proposal_id)
        else:
            proposal = service.proposal(proposal_id)
            args = arguments(proposal, feedback_id)
            args["recommendation"] = verdicts[min(coordinator.state["round"] - 1, len(verdicts) - 1)]
            service.submit_feedback(**args)
        if lost:
            raise TimeoutError("Response lost after service write")
        return {"stdout": json.dumps({"status": "SUCCESS", "usage": {"total_tokens": 10}, "conversation_id": "test-only"}), "stderr": "", "exit_code": 0, "reason": None}
    return run


def test_request_changes_then_accept_and_no_operator_effects(run_fixture):
    coordinator, doc = run_fixture
    coordinator.runner = fake_client(coordinator, doc)
    result = coordinator.run()
    assert result["status"] == "awaiting_operator_review"
    assert result["round"] == 2 and len(result["attempts"]) == 4
    assert result["tokens_observed"] == 40
    for proposal in coordinator.service.store.list("proposal"):
        assert proposal["review_status"] == proposal["publication_status"] == "pending"
        assert "grant" not in proposal
    assert coordinator.service.store.list("attempt") == []


def test_legacy_execution_applies_explicit_client_environment(run_fixture, monkeypatch):
    coordinator, document = run_fixture
    monkeypatch.setenv("AK_TEST_ROUTE_SOURCE", "test-only-value")
    for role in ("author", "reviewer"):
        coordinator.config[role]["environment"] = {"AK_TEST_ROUTE_TARGET": "AK_TEST_ROUTE_SOURCE"}
    coordinator.save()
    client = fake_client(coordinator, document, ("accept",))
    def run(*args, env=None):
        assert env["AK_TEST_ROUTE_TARGET"] == "test-only-value"
        return client(*args)
    monkeypatch.setattr("agent_knowledge.coordinator.run_process", run)
    coordinator.runner = run
    assert coordinator.run()["status"] == "awaiting_operator_review"


@pytest.mark.parametrize("verdicts,same,expected", [(("request_changes",), False, "round_limit"),
                                                  (("request_changes",), True, "no_progress"),
                                                  (("blocked",), False, "blocked")])
def test_limits_no_progress_blocked(run_fixture, verdicts, same, expected):
    coordinator, doc = run_fixture
    coordinator.runner = fake_client(coordinator, doc, verdicts, same)
    assert coordinator.run()["status"] == expected
    assert len(coordinator.state["attempts"]) <= 6


def test_loss_reconciles_service_on_restart_without_replay(run_fixture):
    coordinator, doc = run_fixture
    coordinator.runner = fake_client(coordinator, doc, ("accept",), lost=True)
    assert coordinator.run()["status"] == "uncertain"
    assert len(coordinator.state["attempts"]) == 1
    restarted = Coordinator(coordinator.directory)
    restarted.runner = fake_client(restarted, doc, ("accept",))
    assert restarted.run()["status"] == "awaiting_operator_review"
    assert len(restarted.state["attempts"]) == 2


def test_timeout_with_written_artifact_stops_until_explicit_resume(run_fixture):
    coordinator, doc = run_fixture
    client = fake_client(coordinator, doc, ("accept",))
    def timeout(*args):
        return dict(client(*args), reason="timeout")
    coordinator.runner = timeout
    assert coordinator.run()["status"] == "timeout"
    assert len(coordinator.state["attempts"]) == 1
    restarted = Coordinator(coordinator.directory)
    restarted.runner = fake_client(restarted, doc, ("accept",))
    assert restarted.run()["status"] == "awaiting_operator_review"
    assert len(restarted.state["attempts"]) == 2


def test_lost_reviewer_response_is_reconciled_without_new_call(run_fixture):
    coordinator, doc = run_fixture
    client = fake_client(coordinator, doc, ("accept",))
    def run(*args):
        result = client(*args)
        if coordinator.state["phase"] == "reviewer":
            raise TimeoutError("Lost reviewer response")
        return result
    coordinator.runner = run
    assert coordinator.run()["status"] == "uncertain"
    def no_replay(*args):
        raise AssertionError("A saved feedback record must prevent replay")
    assert Coordinator(coordinator.directory, no_replay).run()["status"] == "awaiting_operator_review"


@pytest.mark.parametrize("reason", [None, "timeout", "stopped"])
def test_success_without_artifact_and_timeout_never_replay(run_fixture, reason):
    coordinator, _ = run_fixture
    calls = []
    def run(*args):
        calls.append(1)
        return {"stdout": '{"response":"done"}', "stderr": "", "exit_code": 0, "reason": reason}
    coordinator.runner = run
    assert coordinator.run()["status"] == (reason or "uncertain")
    restarted = Coordinator(coordinator.directory, run)
    assert restarted.run()["status"] == "uncertain"
    assert len(calls) == 1


def test_crash_after_started_and_baseline_change(run_fixture):
    coordinator, _ = run_fixture
    attempt_id = coordinator.state["id"] + "-r1-author"
    coordinator.state["attempts"] = [{"id": attempt_id, "status": "started"}]
    coordinator.save("running")
    assert Coordinator(coordinator.directory).run()["status"] == "uncertain"
    (coordinator.directory.parent / "source" / "changed.txt").write_text("changed")
    assert Coordinator(coordinator.directory).run()["status"] == "baseline_changed"


def test_total_deadline_stop_and_preflight(run_fixture, monkeypatch):
    coordinator, _ = run_fixture
    assert not any(item["available"] for item in preflight(coordinator.config).values())
    (coordinator.directory / "STOP").touch()
    assert coordinator.run()["status"] == "stopped"
    (coordinator.directory / "STOP").unlink()
    coordinator.state["deadline"] = time.time() - 1
    coordinator.save()
    assert coordinator.run()["status"] == "budget_exhausted"
    coordinator.state["deadline"] = time.time() + 60
    coordinator.save("ready")
    def expire_during_prompt():
        coordinator.state["deadline"] = time.time() - 1
        return "expired during preparation"
    monkeypatch.setattr(coordinator, "prompt", expire_during_prompt)
    def never_launch(*args):
        pytest.fail("An exhausted deadline must prevent process launch")
    coordinator.runner = never_launch
    assert coordinator.run()["status"] == "budget_exhausted"
    assert coordinator.state["attempts"][-1]["status"] == "not_started"


def test_real_process_timeout_and_structured_output(tmp_path, monkeypatch):
    monkeypatch.setenv("TEST_API_KEY", "private-value-123")
    result = run_process([sys.executable, "-c", "import time;print('start',flush=True);time.sleep(10)"], str(tmp_path), "", 0.2)
    assert result["reason"] == "timeout" and result["exit_code"] != 0
    result = run_process([sys.executable, "-c", "print('private-value-123')"], str(tmp_path), "", 5)
    assert "private-value" not in result["stdout"]
    assert parse_output('{"event":"init","session_id":"a"}\n{"usage":{"total_tokens":3}}')["client_run_ids"] == ["a"]


def test_config_validation_rejects_credentials_and_malformed_argv(tmp_path):
    config = {"state": "state.sqlite", "space_id": "demo", "source": "source", "task": "audit",
              "author": {"kind": "deepseek", "command": ["dsh"], "cwd": str(tmp_path)},
              "reviewer": {"kind": "antigravity", "command": ["agy"], "cwd": str(tmp_path)}}
    for args in ("not-an-array", ["--api-key", "secret"], [1]):
        bad = copy.deepcopy(config)
        bad["author"]["args"] = args
        with pytest.raises(KnowledgeError):
            validate_config(bad)
    for field, value in (("state", "postgresql://user:secret@host/db"), ("task", {}), ("max_rounds", 1.5), ("total_timeout", float("inf"))):
        with pytest.raises(KnowledgeError):
            validate_config(dict(config, **{field: value}))
