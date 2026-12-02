"""Opt-in local scheduler consent, revocation and operator settings UI."""

import copy
from dataclasses import replace
import json
import os
import subprocess
import sys

import pytest

from agent_knowledge.client import Client
from agent_knowledge.errors import Conflict, Denied, KnowledgeError
from agent_knowledge.scheduler import Scheduler
from agent_knowledge.service import Identity, Service
from agent_knowledge.settings import SettingsController, SettingsWindow
from conftest import managed_agent
from test_coordinator import run_fixture, fake_client


@pytest.fixture
def managed_config(run_fixture):
    coordinator, document = run_fixture
    operator = Service(coordinator.service.store, Identity.local(operator=True))
    author = managed_agent(operator, "scheduled-author")
    reviewer = managed_agent(operator, "scheduled-reviewer")
    controller = SettingsController(operator)
    state = controller.load("demo")
    assert not state["enabled"]
    policy = controller.save(state, True, "Allow this project's bounded local collaboration")["unattended"]
    config = copy.deepcopy(coordinator.config)
    config.update(feature_key="source-audit", scope=["src"], unattended_revision=policy["revision"])
    config["author"]["agent_id"] = author.identity.agent_id
    config["reviewer"]["agent_id"] = reviewer.identity.agent_id
    return operator, controller, config, document, coordinator.directory.parent


def test_setting_defaults_off_and_is_operator_only(run_fixture):
    coordinator, _ = run_fixture
    operator = Service(coordinator.service.store, Identity.local(operator=True))
    managed_agent(operator, "a")
    state = SettingsController(operator).load("demo")
    assert not state["enabled"]
    agent = Service(operator.store, replace(operator.identity, operator=False, agent_id="a"))
    with pytest.raises(Denied):
        agent.configure_unattended("demo", True, state["expected"], "Self authorization")
    with pytest.raises(Denied):
        Client(agent, agent=True).call("configure_unattended", {})
    assert "configure_unattended" not in {t["name"] for t in Client(agent, True).schemas()}
    for value in ("true", 1, None):
        with pytest.raises(KnowledgeError):
            operator.configure_unattended("demo", value, state["expected"], "Invalid toggle")
    with pytest.raises(Denied):
        Scheduler.create(coordinator.directory.parent / "off", coordinator.config)


def test_enabled_scheduler_runs_bounded_work_and_broadcasts(managed_config):
    operator, _, config, document, directory = managed_config
    worker = Service(operator.store, replace(operator.identity, operator=False,
                                             agent_id=config["author"]["agent_id"]))
    with pytest.raises(Denied):
        worker.start_task("demo", "An enabled toggle alone grants no task permission")
    scheduler = Scheduler.create(directory / "enabled", config)
    scheduler.runner = fake_client(scheduler, document)
    assert "human operator approved" in scheduler.prompt()
    assert scheduler.run()["status"] == "awaiting_operator_review"
    team = operator._team("demo")
    assert len(team["works"]) == 2
    assert all(w["status"] == "delivered" and w["automation"]["approved_by"] == operator.identity.name
               for w in team["works"].values())
    assert len(team["messages"]) == 2
    assert all(p["review_status"] == p["publication_status"] == "pending" for p in operator.store.list("proposal"))
    revision = team["version"]
    assert scheduler.step()["status"] == "awaiting_operator_review"
    assert operator._team("demo")["version"] == revision


def test_disable_revokes_worker_and_requests_process_stop(managed_config):
    operator, controller, config, _, directory = managed_config
    scheduler = Scheduler.create(directory / "revoked", config)
    author = Service(operator.store, replace(operator.identity, operator=False, agent_id=config["author"]["agent_id"]))
    reviewer = Service(operator.store, replace(author.identity, agent_id=config["reviewer"]["agent_id"]))
    author.start_task("demo", "Approved phase")
    with pytest.raises(Denied):
        reviewer.start_task("demo", "Reviewer cannot execute during author phase")
    observed = []
    def runner(argv, cwd, prompt, timeout, stopped):
        controller.save(controller.load("demo"), False, "Stop unattended calls")
        observed.append(stopped())
        with pytest.raises(Denied):
            author.start_task("demo", "Revoked")
        return {"stdout": "{}", "stderr": "", "exit_code": 0, "reason": "stopped"}
    scheduler.runner = runner
    assert scheduler.step()["status"] == "stopped"
    assert observed == [True]
    controller.save(controller.load("demo"), True, "Permit newly reviewed runs")
    assert scheduler.step()["status"] == "authorization_required"
    assert len(scheduler.state["attempts"]) == 1


def test_policy_config_roles_and_duplicate_boundaries(managed_config):
    operator, controller, config, _, directory = managed_config
    with pytest.raises(Conflict):
        controller.save(dict(controller.load("demo"), expected=0), False, "Stale window")
    for change in ({"scope": ["../src"]}, {"unattended_revision": True}, {"feature_key": ""}):
        with pytest.raises(KnowledgeError):
            Scheduler.create(directory / "invalid", dict(config, **change))
    bad = copy.deepcopy(config)
    bad["reviewer"]["agent_id"] = bad["author"]["agent_id"]
    with pytest.raises(KnowledgeError):
        Scheduler.create(directory / "same-agent", bad)
    scheduler = Scheduler.create(directory / "first", config)
    with pytest.raises(Conflict):
        Scheduler.create(directory / "duplicate", config)
    assert len(operator._team("demo")["works"]) == 2
    operator.reconcile_work("demo", f"{scheduler.run_id}-author", "Inspected unstarted run")
    operator.reconcile_work("demo", f"{scheduler.run_id}-reviewer", "Inspected unstarted run")


def test_real_worker_environment_is_bound_to_the_approved_agent(managed_config, monkeypatch):
    _, _, config, document, directory = managed_config
    scheduler = Scheduler.create(directory / "environment", config)
    fake = fake_client(scheduler, document, ("accept",))
    seen = []
    def run(argv, cwd, prompt, timeout, stopped, on_started=None, env=None):
        expected = config[scheduler.state["phase"]]["agent_id"]
        assert env["AK_AGENT_ID"] == expected
        seen.append(expected)
        return fake(argv, cwd, prompt, timeout, stopped)
    monkeypatch.setattr("agent_knowledge.scheduler.run_process", run)
    monkeypatch.setattr("agent_knowledge.scheduler.preflight", lambda cfg: {p: {"available": True} for p in ("author", "reviewer")})
    scheduler.runner = run
    assert scheduler.run()["status"] == "awaiting_operator_review"
    assert seen == [config["author"]["agent_id"], config["reviewer"]["agent_id"]]


def test_tk_window_persists_toggle_and_detects_stale_settings(managed_config):
    operator, controller, _, _, _ = managed_config
    tk = pytest.importorskip("tkinter")
    try:
        root = tk.Tk()
    except tk.TclError:
        pytest.skip("A local GUI display is unavailable")
    root.withdraw()
    try:
        window = SettingsWindow(root, controller, "demo")
        root.update_idletasks()
        assert window.enabled.get()
        operator.configure_team("demo", "Progress changed while the settings window was open")
        window.enabled.set(False)
        window.reason.set("Disable from the local GUI")
        window.save_button.invoke()
        assert not controller.load("demo")["enabled"]
        stale = dict(window.state)
        controller.save(controller.load("demo"), True, "Changed in another window")
        window.state = stale
        window.reason.set("Attempt stale save")
        window.save_button.invoke()
        assert "reload" in window.status.get().lower()
        assert controller.load("demo")["enabled"]
        window.project.set("missing-project")
        window.reload()
        assert window.state is None and "disabled" in window.save_button.state()
    finally:
        root.destroy()


def test_managed_worker_permissions_through_real_stdio(managed_config):
    _, controller, config, _, directory = managed_config
    scheduler = Scheduler.create(directory / "stdio", config)
    def invoke(agent_id):
        requests = [{"id": 1, "method": "initialize"}, {"method": "notifications/initialized"},
            {"id": 2, "method": "tools/call", "params": {"name": "start_task",
             "arguments": {"space_id": "demo", "title": "Bounded worker connectivity check"}}},
            {"id": 3, "method": "tools/call", "params": {"name": "configure_unattended", "arguments": {}}}]
        result = subprocess.run([sys.executable, "-m", "agent_knowledge", "--agent-id", agent_id, "mcp"],
            input="\n".join(json.dumps(dict(r, jsonrpc="2.0")) for r in requests) + "\n",
            capture_output=True, text=True, timeout=20, env=dict(os.environ, AK_DATABASE_URL=config["state"]))
        assert result.returncode == 0, result.stderr
        return [json.loads(line)["result"] for line in result.stdout.splitlines()]
    assert not invoke(config["author"]["agent_id"])[1]["isError"]
    assert invoke(config["reviewer"]["agent_id"])[1]["isError"]
    controller.save(controller.load("demo"), False, "Stop actual MCP worker permissions")
    result = invoke(config["author"]["agent_id"])
    assert result[1]["isError"] and result[2]["isError"]
    assert scheduler.step()["status"] == "authorization_required"


def test_space_write_revocation_stops_dispatch_without_calling_worker(managed_config):
    operator, _, config, _, directory = managed_config
    scheduler = Scheduler.create(directory / "acl-revocation", config)
    space = operator.store.get("space", "demo")
    space["members"][operator.identity.name] = ["read"]
    operator.store.put("space", "demo", space, space["version"])
    assert scheduler.stopped()
    worker = Service(operator.store, replace(operator.identity, operator=False,
                                             agent_id=config["author"]["agent_id"]))
    with pytest.raises(Denied):
        worker.start_task("demo", "Revoked space writes")
    with pytest.raises(Denied):
        scheduler.step()
    assert scheduler.state["attempts"] == []
