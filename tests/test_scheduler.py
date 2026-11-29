"""Simulated providers and real local processes; no model requests are made."""

import copy
from concurrent.futures import ThreadPoolExecutor
import json
import os
import subprocess
import sys
import time

import pytest

from agent_knowledge.client import Client
from agent_knowledge.errors import Conflict, Denied, KnowledgeError
from agent_knowledge.locking import scheduler_lock
from agent_knowledge.scheduler import Scheduler, process_identity
from agent_knowledge.service import Identity, Service
from test_coordinator import run_fixture, fake_client
from test_feedback import arguments


@pytest.fixture
def scheduled(run_fixture):
    coordinator, document = run_fixture
    scheduler = Scheduler.create(coordinator.directory.parent / "mail-run", coordinator.config)
    scheduler.runner = fake_client(scheduler, document)
    return scheduler, document


def latest(scheduler):
    return scheduler.service.mailbox_run(scheduler.run_id)["messages"][-1]


def test_managed_team_requires_stopped_scheduler_and_blocks_old_execution(scheduled):
    scheduler, _ = scheduled
    operator = Service(scheduler.store, Identity.local(operator=True))
    with pytest.raises(Conflict):
        operator.configure_team("demo", "Managed work")
    scheduler.control("stop")
    with scheduler_lock(scheduler.store.location):
        with pytest.raises(Conflict):
            operator.configure_team("demo", "Managed work")
    assert operator._team("demo") is None
    operator.configure_team("demo", "Managed work")
    scheduler.reload()  # Reading history remains available after conversion.
    assert scheduler.step()["status"] == "authorization_required"
    directory = scheduler.directory.parent / "forbidden-managed-run"
    with pytest.raises(Denied):
        Scheduler.create(directory, scheduler.config)
    assert not directory.exists()
    from agent_knowledge.coordinator import Coordinator
    with pytest.raises(Denied):
        Coordinator.create(directory, scheduler.config)
    assert not directory.exists()


def test_loop_routes_atomic_handoffs_and_no_publication(scheduled):
    scheduler, _ = scheduled
    assert scheduler.run(once=True)["phase"] == "reviewer"
    first = scheduler.service.mailbox_run(scheduler.run_id)
    assert [m["recipient_role"] for m in first["messages"]] == ["deepseek", "antigravity"]
    assert first["messages"][0]["status"] == "succeeded"
    assert first["messages"][1]["candidate_commit"]
    assert scheduler.run()["status"] == "awaiting_operator_review"
    run = scheduler.service.mailbox_run(scheduler.run_id)
    assert len(run["messages"]) == 4
    assert all(m["status"] == "succeeded" for m in run["messages"])
    assert run["messages"][2]["feedback_id"] == scheduler.run_id + "-r1-feedback"
    for p in scheduler.store.list("proposal"):
        assert p["review_status"] == p["publication_status"] == "pending"
        assert "grant" not in p
    with scheduler.store.connection() as db:
        events = db.execute("SELECT version,body FROM events WHERE kind='mailbox_run' AND key=? ORDER BY version", (scheduler.run_id,)).fetchall()
    assert [v for v, _ in events] == list(range(1, run["version"] + 1))
    handoffs = [json.loads(body) for _, body in events if json.loads(body).get("last_event", {}).get("type") == "handoff"]
    assert len(handoffs) == 4
    assert all(e["messages"][-2]["status"] == "succeeded" for e in handoffs[:-1])


def test_idempotency_access_and_unknown_role(scheduled):
    scheduler, _ = scheduled
    run = scheduler.service.mailbox_run(scheduler.run_id)
    args = dict(run_id=scheduler.run_id, **run["instruction"])
    assert scheduler.service.send_message(**args) == scheduler.service.send_message(**args)
    with pytest.raises(Conflict):
        scheduler.service.send_message(**dict(args, proposal_id="other"))
    with pytest.raises(KnowledgeError):
        scheduler.service.send_message(**dict(args, recipient_role="unknown"))
    with pytest.raises(KnowledgeError):
        scheduler.service.list_mailbox(scheduler.run_id, "unknown")
    other = Service(scheduler.store, Identity("bob"))
    with pytest.raises(Denied):
        other.list_mailbox(scheduler.run_id, "deepseek")
    assert scheduler.service.list_mailbox(scheduler.run_id, "antigravity") == []
    tools = {t["name"] for t in Client(scheduler.service, agent=True).schemas()}
    assert {"send_message", "get_message", "list_mailbox"} <= tools
    assert "message_lease" not in tools


def test_claim_exclusion_renewal_and_fencing(scheduled):
    scheduler, _ = scheduled
    message = latest(scheduler)
    def claim(owner):
        try:
            return scheduler.service.message_lease(scheduler.run_id, message["message_id"], owner, "claim")
        except Conflict:
            return None
    with ThreadPoolExecutor(2) as pool:
        results = list(pool.map(claim, ["worker-a", "worker-b"]))
    claimed = next(r for r in results if r)
    assert sum(r is not None for r in results) == 1
    args = (scheduler.run_id, message["message_id"], claimed["lease_owner"])
    renewed = scheduler.service.message_lease(*args, "renew", token=claimed["fencing_token"])
    assert renewed["lease_until"] >= claimed["lease_until"]
    with pytest.raises(Conflict):
        scheduler.service.message_lease(*args, "succeeded", token=0)
    run = scheduler.service.mailbox_run(scheduler.run_id)
    run["messages"][-1].update(lease_until=time.time() - 1)
    scheduler.store.put("mailbox_run", scheduler.run_id, run, run["version"])
    with pytest.raises(Conflict):
        scheduler.service.message_lease(*args, "succeeded", token=claimed["fencing_token"])
    with pytest.raises(Conflict):
        claim_result = scheduler.service.message_lease(scheduler.run_id, message["message_id"], "new", "claim")
    # Uncertain execution is reconciled, never reclaimed just because a lease expired.


def test_retry_bound_and_increasing_fence(scheduled):
    scheduler, _ = scheduled
    message = latest(scheduler)
    previous = 0
    for index in range(3):
        claimed = scheduler.lease(message, "claim")
        assert claimed["fencing_token"] > previous
        previous = claimed["fencing_token"]
        result = scheduler.lease(claimed, "retry_wait", error={"code": "not_launched"})
        if index < 2:
            run = scheduler.service.mailbox_run(scheduler.run_id)
            run["messages"][-1]["available_at"] = 0
            scheduler.store.put("mailbox_run", scheduler.run_id, run, run["version"])
    assert result["status"] == "manual"


def test_single_scheduler_lock_does_not_block_service(scheduled):
    scheduler, _ = scheduled
    with scheduler_lock(scheduler.store.location):
        with pytest.raises(Conflict):
            with scheduler_lock(scheduler.store.location):
                pytest.fail("Second scheduler entered")
        if os.name == "nt":
            with pytest.raises(Conflict):
                with scheduler_lock(scheduler.store.location.upper()):
                    pytest.fail("Path casing bypassed scheduler exclusion")
        scheduler.service.start_task("demo", "MCP remains writable")
        requests = [dict(jsonrpc="2.0", id=1, method="initialize"),
                    dict(jsonrpc="2.0", method="notifications/initialized"),
                    dict(jsonrpc="2.0", id=2, method="tools/list"),
                    dict(jsonrpc="2.0", id=3, method="tools/call", params={"name": "list_mailbox", "arguments": {"run_id": scheduler.run_id, "recipient_role": "deepseek"}}),
                    dict(jsonrpc="2.0", id=4, method="tools/call", params={"name": "get_message", "arguments": {"run_id": scheduler.run_id, "message_id": latest(scheduler)["message_id"]}}),
                    dict(jsonrpc="2.0", id=5, method="tools/call", params={"name": "send_message", "arguments": dict(run_id=scheduler.run_id, **scheduler.record["instruction"])})]
        result = subprocess.run([sys.executable, "-m", "agent_knowledge", "--state", scheduler.store.location, "mcp"],
                                input="\n".join(json.dumps(r) for r in requests) + "\n", text=True,
                                capture_output=True, timeout=20, env=dict(os.environ, AK_DATABASE_URL=scheduler.store.location))
        assert result.returncode == 0, result.stderr
        replies = [json.loads(line) for line in result.stdout.splitlines()]
        assert "send_message" in {t["name"] for t in replies[1]["result"]["tools"]}
        assert all(not r["result"]["isError"] for r in replies[2:4])
        assert replies[4]["result"]["isError"]  # Legacy reads remain available; MCP writes require onboarding.


@pytest.mark.parametrize("verdicts,same,status", [(("request_changes",), False, "round_limit"),
                                                 (("request_changes",), True, "no_progress"),
                                                 (("blocked",), False, "blocked")])
def test_limits(scheduled, verdicts, same, status):
    scheduler, document = scheduled
    scheduler.runner = fake_client(scheduler, document, verdicts, same)
    assert scheduler.run()["status"] == status


def test_response_loss_and_crash_before_handoff(scheduled):
    scheduler, document = scheduled
    scheduler.runner = fake_client(scheduler, document, ("accept",), lost=True)
    assert scheduler.run(once=True)["status"] == "uncertain"
    restarted = Scheduler(scheduler.store.location, scheduler.run_id)
    restarted.runner = fake_client(restarted, document, ("accept",))
    assert restarted.run(once=True)["status"] == "uncertain"
    assert restarted.run(once=True, confirm_exited=True)["phase"] == "reviewer"
    assert len(restarted.state["attempts"]) == 1
    assert restarted.run()["status"] == "awaiting_operator_review"
    assert len(restarted.state["attempts"]) == 2
    assert len(restarted.service.mailbox_run(restarted.run_id)["messages"]) == 2


def test_alive_child_prevents_handoff_and_pid_reuse_is_distinct(scheduled):
    scheduler, document = scheduled
    scheduler.runner = fake_client(scheduler, document, lost=True)
    scheduler.run(once=True)
    run = scheduler.service.mailbox_run(scheduler.run_id)
    run["state"]["attempts"][-1].update(pid=os.getpid(), process_identity=process_identity(os.getpid()))
    scheduler.store.put("mailbox_run", scheduler.run_id, run, run["version"])
    assert "still alive" in scheduler.run(once=True, confirm_exited=True)["detail"]
    run = scheduler.service.mailbox_run(scheduler.run_id)
    run["state"]["attempts"][-1]["process_identity"] = "old-process-creation-time"
    scheduler.store.put("mailbox_run", scheduler.run_id, run, run["version"])
    assert scheduler.run(once=True)["phase"] == "reviewer"


@pytest.mark.parametrize("reason", [None, "timeout"])
def test_zero_exit_without_artifact_never_replayed(scheduled, reason):
    scheduler, _ = scheduled
    calls = []
    def empty(*args):
        calls.append(1)
        return dict(stdout='{"status":"done"}', stderr="", exit_code=0, reason=reason)
    scheduler.runner = empty
    assert scheduler.run(once=True)["status"] == (reason or "uncertain")
    assert scheduler.run(once=True)["status"] == "uncertain"
    assert len(calls) == 1


def test_dry_run_cancel_stop_budget_and_stale_binding(scheduled):
    scheduler, _ = scheduled
    before = scheduler.service.mailbox_run(scheduler.run_id)
    assert scheduler.run(once=True, dry_run=True)["dry_run"]
    assert scheduler.service.mailbox_run(scheduler.run_id) == before
    scheduler.control("stop")
    assert scheduler.run(once=True)["status"] == "stopped"
    scheduler.control("resume")
    scheduler.run(once=True)
    run = scheduler.service.mailbox_run(scheduler.run_id)
    with pytest.raises(Conflict):
        scheduler.service.send_message(run_id=scheduler.run_id, **dict(run["instruction"], candidate_commit="0" * 40))
    scheduler.control("cancel")
    assert scheduler.run(once=True)["status"] == "cancelled"
    with pytest.raises(Conflict):
        scheduler.control("resume")


def test_budget_and_baseline_stop_without_client(scheduled):
    scheduler, _ = scheduled
    scheduler.state["deadline"] = time.time() - 1
    scheduler.save()
    assert scheduler.run(once=True)["status"] == "budget_exhausted"


def test_real_child_heartbeat_timeout_and_receipt(scheduled, monkeypatch):
    from agent_knowledge.coordinator import run_process
    scheduler, _ = scheduled
    scheduler.config.update(lease_seconds=3, author_timeout=1.4)
    scheduler.config["author"]["command"] = [sys.executable, "-c",
        "import sys,time;print('{\"session_id\":\"local-process-only\"}',flush=True);sys.stderr.write('x'*100000);sys.stderr.flush();time.sleep(10)"]
    scheduler.save()
    scheduler.runner = run_process
    monkeypatch.setattr("agent_knowledge.scheduler.preflight", lambda _: {"author": {"available": True}, "reviewer": {"available": True}})
    assert scheduler.run(once=True)["status"] == "timeout"
    attempt = scheduler.state["attempts"][-1]
    assert attempt["process_identity"] and attempt["returned"]
    assert attempt["client_run_ids"] == ["local-process-only"]
    assert process_identity(attempt["pid"]) != attempt["process_identity"]
    receipt = json.loads((scheduler.directory / (attempt["id"] + ".process.json")).read_text())
    assert len(receipt["stderr"]) == 100000
    with scheduler.store.connection() as db:
        events = [json.loads(row[0]) for row in db.execute("SELECT body FROM events WHERE kind='mailbox_run' AND key=?", (scheduler.run_id,))]
    assert any(e.get("last_event", {}).get("type") == "renew" for e in events)


def test_crash_at_atomic_handoff_and_historical_retry(scheduled, monkeypatch):
    scheduler, document = scheduled
    original = scheduler.store.put
    def crash(kind, key, value, expected=0):
        if kind == "mailbox_run" and value.get("last_event", {}).get("type") == "handoff":
            raise RuntimeError("Simulated crash before atomic handoff commit")
        return original(kind, key, value, expected)
    monkeypatch.setattr(scheduler.store, "put", crash)
    with pytest.raises(RuntimeError):
        scheduler.run(once=True)
    before = scheduler.service.mailbox_run(scheduler.run_id)
    assert len(before["messages"]) == 1 and before["messages"][0]["status"] == "running"
    assert len(scheduler.store.list("proposal")) == 1
    monkeypatch.setattr(scheduler.store, "put", original)
    # Simulate time passing after the crashed scheduler's lease.
    before["messages"][0]["lease_until"] = 0
    original("mailbox_run", scheduler.run_id, before, before["version"])
    restarted = Scheduler(scheduler.store.location, scheduler.run_id)
    restarted.runner = fake_client(restarted, document, ("accept",))
    assert restarted.run(once=True)["phase"] == "reviewer"
    after = restarted.service.mailbox_run(restarted.run_id)
    assert len(after["messages"]) == 2
    assert len(restarted.state["attempts"]) == 1
    first = after["messages"][0]
    args = {k: first[k] for k in before["instruction"]}
    assert restarted.service.send_message(run_id=restarted.run_id, business_key=first["business_key"], **args) == first
    with pytest.raises(Conflict):
        restarted.service.send_message(run_id=restarted.run_id, business_key=first["business_key"], **dict(args, candidate_commit="wrong"))


def test_unknown_schema_and_existing_data_compatibility(scheduled):
    scheduler, _ = scheduled
    assert scheduler.service.task(scheduler.record["task_id"])["owner"] == Identity.local().name
    with scheduler.store.connection() as db:
        assert db.execute("SELECT version FROM schema_version").fetchall() == [(1,)]
    run = scheduler.service.mailbox_run(scheduler.run_id)
    run["schema"] = 999
    scheduler.store.put("mailbox_run", scheduler.run_id, run, run["version"])
    with pytest.raises(KnowledgeError):
        Scheduler(scheduler.store.location, scheduler.run_id)


def test_cancel_during_child_and_old_feedback_cannot_accept_revision(scheduled):
    scheduler, document = scheduled
    client = fake_client(scheduler, document)
    scheduler.run(once=True)
    scheduler.run(once=True)
    scheduler.run(once=True)
    assert scheduler.state["round"] == 2 and scheduler.state["phase"] == "reviewer"
    def old_feedback_only(*args):
        # A prior candidate's effective advice cannot serve as this round's feedback receipt.
        return dict(stdout='{"status":"accept","feedback_id":"old"}', stderr="", exit_code=0)
    scheduler.runner = old_feedback_only
    assert scheduler.run(once=True)["status"] == "uncertain"
    assert scheduler.service.get_feedback(scheduler.run_id + "-r2-proposal")["feedback"] == []
    # Cancelling an uncertain outcome never launches a new call or grants publication.
    scheduler.control("cancel")
    assert scheduler.run(once=True)["status"] == "cancelled"


def test_active_cancellation_receipt(scheduled):
    scheduler, _ = scheduled
    def cancelled(*args):
        scheduler.control("cancel")
        assert args[-1]()
        return dict(stdout="{}", stderr="", exit_code=1, reason="stopped")
    scheduler.runner = cancelled
    assert scheduler.run(once=True)["status"] == "cancelled"
    assert latest(scheduler)["status"] == "cancelled"


def test_resident_parks_after_timeout_and_explicit_resume(scheduled, monkeypatch):
    scheduler, document = scheduled
    client = fake_client(scheduler, document, ("accept",))
    scheduler.config["poll_interval"] = 0.01
    scheduler.save()
    calls = []
    def timeout_once(*args):
        calls.append(1)
        return dict(client(*args), reason="timeout" if len(calls) == 1 else None)
    scheduler.runner = timeout_once
    idle_ticks = []
    original_sleep = time.sleep
    def control_tick(_):
        idle_ticks.append(scheduler.state["status"])
        if len(idle_ticks) == 1:
            assert scheduler.state["status"] == "timeout" and len(calls) == 1
        elif len(idle_ticks) == 2:
            assert len(calls) == 1
            scheduler.control("resume")
        elif scheduler.state["status"] == "awaiting_operator_review":
            scheduler.control("stop")
        if len(idle_ticks) > 30:
            pytest.fail("Resident scheduler did not respond to control")
        original_sleep(0.02)
    monkeypatch.setattr("agent_knowledge.scheduler.time.sleep", control_tick)
    assert scheduler.run(resident=True)["status"] == "stopped"
    assert len(calls) == 2


def test_known_not_started_retries_are_bounded(scheduled):
    from agent_knowledge.errors import ProcessNotStarted
    scheduler, _ = scheduled
    calls = []
    def unavailable(*args):
        calls.append(1)
        raise ProcessNotStarted("OS refused creation")
    scheduler.runner = unavailable
    for index in range(3):
        result = scheduler.run(once=True)
        if index < 2:
            assert result["status"] == "ready" and latest(scheduler)["status"] == "retry_wait"
            assert scheduler.run(once=True)["status"] == "ready"
            assert len(calls) == index + 1
            run = scheduler.service.mailbox_run(scheduler.run_id)
            run["messages"][-1]["available_at"] = 0
            scheduler.store.put("mailbox_run", scheduler.run_id, run, run["version"])
    assert result["status"] == "manual" and len(calls) == 3


def test_legacy_coordinator_obeys_same_scheduler_lock(scheduled):
    from agent_knowledge.coordinator import Coordinator
    scheduler, _ = scheduled
    legacy = Coordinator(scheduler.directory.parent / "run")
    with scheduler_lock(scheduler.store.location):
        with pytest.raises(Conflict):
            legacy.run()


@pytest.mark.parametrize("author,reviewer", [("codex", "claude"), ("claude", "codex"),
                                           ("deepseek", "codex"), ("codex", "antigravity"),
                                           ("opencode", "codex"), ("deepseek", "opencode")])
def test_configurable_client_roles_and_mcp_discovery(run_fixture, author, reviewer):
    coordinator, document = run_fixture
    config = copy.deepcopy(coordinator.config)
    config["author"]["kind"] = author
    config["reviewer"]["kind"] = reviewer
    scheduler = Scheduler.create(coordinator.directory.parent / "four-client-run", config)
    seen = []
    def client(argv, cwd, prompt, timeout, stopped):
        from agent_knowledge.adapters import invocation
        kind = scheduler.config[scheduler.state["phase"]]["kind"]
        expected, _ = invocation(scheduler.config[scheduler.state["phase"]], prompt)
        assert argv == expected
        seen.append(kind)
        proposal_id, feedback_id = scheduler.ids()
        if scheduler.state["phase"] == "author":
            doc = copy.deepcopy(document)
            doc["body"] = "Audited round " + str(scheduler.state["round"])
            scheduler.service.propose("demo", scheduler.state["baseline"]["knowledge"],
                [{"action": "upsert", "path": "audit.md", "document": doc}], "Audit", proposal_id)
        else:
            proposal = scheduler.service.proposal(proposal_id)
            value = arguments(proposal, feedback_id)
            value["recommendation"] = "request_changes" if scheduler.state["round"] == 1 else "accept"
            scheduler.service.submit_feedback(**value)
        return dict(stdout='{"thread_id":"mock-only","usage":{"input_tokens":2,"output_tokens":3}}',
                    stderr="", exit_code=0)
    scheduler.runner = client
    discovery = scheduler.service.list_mailbox_runs("demo", author)
    assert discovery == [{"run_id": scheduler.run_id, "task_id": scheduler.record["task_id"],
                          "status": "ready", "roles": sorted({author, reviewer})}]
    assert Service(scheduler.store, Identity("bob")).list_mailbox_runs("demo") == []
    with pytest.raises(Denied):
        Service(scheduler.store, Identity("outsider")).list_mailbox_runs("demo")
    assert scheduler.run()["status"] == "awaiting_operator_review"
    run = scheduler.service.mailbox_run(scheduler.run_id)
    assert [m["recipient_role"] for m in run["messages"]] == [author, reviewer, author, reviewer]
    assert seen == [author, reviewer, author, reviewer]
    assert scheduler.state["tokens_observed"] == 20
    assert all(p["review_status"] == p["publication_status"] == "pending" for p in scheduler.store.list("proposal"))
    schemas = {s["name"]: s["inputSchema"] for s in Client(scheduler.service, agent=True).schemas()}
    assert schemas["send_message"]["properties"]["recipient_role"]["enum"] == ["antigravity", "claude", "codex", "deepseek", "opencode"]
    assert "list_mailbox_runs" in schemas
    if (author, reviewer) in {("codex", "claude"), ("opencode", "codex")}:
        first = run["messages"][0]
        instructions = {k: first[k] for k in run["instruction"]}
        calls = [("list_mailbox_runs", {"space_id": "demo", "recipient_role": author}),
                 ("list_mailbox", {"run_id": scheduler.run_id, "recipient_role": reviewer}),
                 ("get_message", {"run_id": scheduler.run_id, "message_id": first["message_id"]}),
                 ("send_message", dict(run_id=scheduler.run_id, business_key=first["business_key"], **instructions))]
        messages = [{"id": 1, "method": "initialize"}, {"method": "notifications/initialized"},
                    {"id": 2, "method": "tools/list"}]
        messages += [{"id": index, "method": "tools/call", "params": {"name": name, "arguments": args}}
                     for index, (name, args) in enumerate(calls, 3)]
        process = subprocess.run([sys.executable, "-m", "agent_knowledge", "--state", scheduler.store.location, "mcp"],
            input="\n".join(json.dumps(dict(m, jsonrpc="2.0")) for m in messages) + "\n",
            capture_output=True, text=True, timeout=20, env=dict(os.environ, AK_DATABASE_URL=scheduler.store.location))
        assert process.returncode == 0, process.stderr
        replies = [json.loads(line)["result"] for line in process.stdout.splitlines()]
        assert len(replies[1]["tools"]) == 28
        assert all(not reply["isError"] for reply in replies[2:5])
        assert replies[5]["isError"]
        assert json.loads(replies[2]["content"][0]["text"])[0]["run_id"] == scheduler.run_id
