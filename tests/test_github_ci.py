import json

import pytest
import yaml

from agent_knowledge.github_ci import fetch_source, prepare_subject, publish
from agent_knowledge.overlap import prepare, subject_digest, write_json
from test_progress_transport import FakeAPI
from test_overlap import response, source


class WorkflowAPI(FakeAPI):
    def __init__(self, base, head):
        super().__init__()
        self.base, self.head = base, head

    def request(self, method, path, data=None):
        if method == "GET" and "/pulls/" in path:
            return {"number": 5, "title": "Task implementation", "body": "Closes #1", "state": "open", "updated_at": "fixed",
                    "base": {"sha": self.base, "repo": {"full_name": "owner/repo"}}, "head": {"sha": self.head}}
        if method == "GET" and "/commits?" in path:
            return [{"sha": self.base}]
        result = super().request(method, path, data)
        if method in {"POST", "PATCH"}:
            result["user"] = {"login": "github-actions[bot]", "type": "Bot"}
        return result


def receipts(checkout, api, base, head, directory, workspace):
    directory.mkdir()
    workspace.mkdir()
    metadata = prepare_subject(api, "owner/repo", "pr", 5, checkout)
    request, manifest = prepare(checkout, "owner/repo", "pr", base, head, metadata["subject"], workspace)
    for name, value in (("input", metadata), ("request", request), ("manifest", manifest), ("report", response(request))):
        write_json(directory / (name + ".json"), value)


def test_ci_subject_contains_related_work_and_linked_requirements(source):
    checkout, base, head = source
    result = prepare_subject(WorkflowAPI(base, head), "owner/repo", "pr", 5, checkout)
    assert result["base_sha"] == base and result["head_sha"] == head
    assert result["subject"]["linked_issues"][0]["task"]["number"] == 1
    task = prepare_subject(WorkflowAPI(base, head), "owner/repo", "task", 1, checkout)
    assert task["head_sha"] == base


def test_publisher_rechecks_input_and_updates_only_bot_summary(source, tmp_path):
    checkout, base, head = source
    api = WorkflowAPI(base, head)
    directory = tmp_path / "report"
    receipts(checkout, api, base, head, directory, tmp_path / "workspace")
    assert publish(api, "owner/repo", "pr", 5, checkout, directory)["changed"]
    assert not publish(api, "owner/repo", "pr", 5, checkout, directory)["changed"]
    api.head = base
    with pytest.raises(ValueError, match="Stale"):
        publish(api, "owner/repo", "pr", 5, checkout, directory)
    assert len(api.writes) == 1


def test_publisher_rejects_retargeting_and_subject_tampering(source, tmp_path):
    checkout, base, head = source
    api = WorkflowAPI(base, head)
    directory = tmp_path / "report"
    receipts(checkout, api, base, head, directory, tmp_path / "workspace")
    with pytest.raises(ValueError, match="target mismatch"):
        publish(api, "owner/repo", "pr", 6, checkout, directory)
    request = json.loads((directory / "request.json").read_text())
    request["subject"] = {"different": "requirements"}
    write_json(directory / "request.json", request)
    with pytest.raises(ValueError, match="binding mismatch"):
        publish(api, "owner/repo", "pr", 5, checkout, directory)
    assert not api.writes


def test_workflow_uses_trusted_tools_and_separate_publish_permissions():
    from pathlib import Path
    raw_workflow = Path(".github/workflows/feature-overlap.yml").read_text()
    assert "opencode" not in raw_workflow.lower()
    assert "setup-node" not in raw_workflow.lower()
    workflow = yaml.safe_load(raw_workflow)
    # PyYAML's YAML 1.1 parser treats the unquoted GitHub key 'on' as a boolean.
    events = workflow.get("on", workflow.get(True))
    assert {"workflow_dispatch", "issues", "pull_request_target"} <= events.keys()
    analyze, publish_job = workflow["jobs"]["analyze"], workflow["jobs"]["publish"]
    assert workflow["permissions"]["issues"] == "read"
    assert publish_job["permissions"]["issues"] == "write"
    source_step = next(s for s in analyze["steps"] if s.get("name", "").startswith("Fetch exact source"))
    assert source_step["working-directory"] == "tools"
    assert "github_ci fetch" in source_step["run"]
    tools = next(s for s in analyze["steps"] if s.get("id") == "tools")
    assert tools["with"]["ref"] == "${{ vars.REVIEW_TOOLS_REF || github.event.repository.default_branch }}"
    review_step = next(s for s in analyze["steps"] if s.get("name", "").startswith("Analyze snapshots"))
    assert review_step["working-directory"] == "tools"
    assert "GH_TOKEN" not in review_step["env"]
    assert review_step["env"]["AK_REVIEW_KEY_ENV"] == "DEEPSEEK_API_KEY"
    install = next(s for s in analyze["steps"] if s.get("name") == "Install trusted internal review services")
    assert install["working-directory"] == "tools" and install["run"] == "python -m pip install ."
    assert any(s.get("name") == "Install trusted internal review services" for s in publish_job["steps"])
    for job in workflow["jobs"].values():
        for step in job["steps"]:
            if "uses" in step:
                assert len(step["uses"].rsplit("@", 1)[1]) == 40


def test_source_fetch_uses_bare_objects_and_ephemeral_credentials(tmp_path, monkeypatch):
    monkeypatch.setenv("GH_TOKEN", "private-token")
    commands = []
    def run(argv, env, **kwargs):
        from types import SimpleNamespace
        assert "private-token" not in " ".join(argv)
        assert env["GIT_CONFIG_KEY_0"] == "http.https://github.com/.extraheader"
        commands.append(argv)
        return SimpleNamespace(returncode=0)
    monkeypatch.setattr("agent_knowledge.github_ci.subprocess.run", run)
    fetch_source("owner/repo", {"base_sha": "a" * 40, "head_sha": "b" * 40}, tmp_path / "source.git")
    assert commands[0][1:3] == ["init", "--bare"]
    assert "fetch" in commands[1] and "checkout" not in commands[1]
    assert not list((tmp_path / "source.git").iterdir())


def test_secret_free_checks_never_request_privileged_pr_execution():
    from pathlib import Path
    workflow = yaml.safe_load(Path(".github/workflows/github-first-checks.yml").read_text())
    events = workflow.get("on", workflow.get(True))
    assert "push" in events and "pull_request" in events
    assert "pull_request_target" not in events
    assert workflow["permissions"] == {"contents": "read"}
    assert set(workflow["jobs"]["regression"]["strategy"]["matrix"]["os"]) == {"ubuntu-24.04", "windows-latest"}
    assert "secrets." not in json.dumps(workflow)


@pytest.mark.parametrize("has_key", [False, True])
def test_review_setup_gate_reports_missing_key_without_disclosing_values(tmp_path, has_key):
    import os
    import subprocess
    import sys
    from pathlib import Path
    workflow = yaml.safe_load(Path(".github/workflows/feature-overlap.yml").read_text())
    job = workflow["jobs"]["analyze"]
    step = next(s for s in job["steps"] if s.get("name") == "Validate review configuration")
    script = step["run"].split("<<'PY'\n", 1)[1].rsplit("\nPY", 1)[0]
    summary = tmp_path / "summary.md"
    environment = dict(os.environ, REVIEW_MODEL="deepseek-flash", REVIEW_API_BASE="https://api.deepseek.com",
                       DEEPSEEK_API_KEY="private-test-key" if has_key else "", GITHUB_STEP_SUMMARY=str(summary))
    result = subprocess.run([sys.executable, "-c", script], env=environment, capture_output=True, text=True, timeout=15)
    assert result.returncode == (0 if has_key else 1)
    combined = result.stdout + result.stderr + (summary.read_text() if summary.exists() else "")
    assert "private-test-key" not in combined
    if not has_key:
        assert "DEEPSEEK_API_KEY" in summary.read_text()
    assert "report_artifact_id" in workflow["jobs"]["publish"]["if"]
