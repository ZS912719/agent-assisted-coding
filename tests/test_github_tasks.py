import io
import json

import pytest

from agent_knowledge.github_tasks import GitHubAPI, GitHubError, TaskTools, repository_name
from agent_knowledge.mcp import serve_client


class FakeAPI:
    def __init__(self):
        self.comments = []
        self.writes = []

    def pages(self, path):
        if "/comments" in path:
            return self.comments.copy()
        return [{"number": 1, "title": "Task"}, {"number": 2, "pull_request": {"url": "pr"}}]

    def request(self, method, path, data=None):
        if method == "GET":
            return {"login": "owner"} if path == "/user" else {"number": 1, "title": "Task"}
        self.writes.append((method, path, data))
        comment = {"id": 10, "user": {"login": "owner"}, "body": data["body"], "html_url": "https://github.com/o/r/issues/1#issuecomment-10"}
        self.comments = [comment]
        return comment


def test_task_reads_and_write_boundary(tmp_path):
    api = FakeAPI()
    client = TaskTools("owner/repo", tmp_path, api=api)
    assert len(client.list_tasks()["tasks"]) == 1
    assert len(client.related_work()["items"]) == 2
    assert "report_progress" not in {x["name"] for x in client.schemas()}
    with pytest.raises(ValueError, match="disabled"):
        client.report_progress(1, "todo", "worker", "device", "Ready")
    assert not api.writes
    assert not list(tmp_path.iterdir())


def test_progress_reuses_own_summary_and_rejects_ambiguity(tmp_path):
    api = FakeAPI()
    client = TaskTools("owner/repo", tmp_path, api=api, allow_writes=True)
    values = (1, "in_progress", "developer", "laptop", "Working")
    assert client.report_progress(*values)["changed"]
    assert not client.report_progress(*values)["changed"]
    client.report_progress(1, "blocked", "developer", "laptop", "Need input")
    assert [w[0] for w in api.writes] == ["POST", "PATCH"]
    api.comments.append(api.comments[0].copy())
    with pytest.raises(ValueError, match="Multiple"):
        client.report_progress(*values)
    assert len(list((tmp_path / ".local/github-receipts").glob("*.json"))) == 1


def test_progress_does_not_edit_another_authors_comment(tmp_path):
    api = FakeAPI()
    api.comments = [{"body": "<!-- agent-knowledge:progress:owner/repo:1 -->\nold", "user": {"login": "other"}, "id": 5}]
    client = TaskTools("owner/repo", tmp_path, api=api, allow_writes=True)
    client.report_progress(1, "todo", "worker", "device", "Ready")
    assert api.writes[0][0] == "POST"


@pytest.mark.parametrize("value", ["../repo", "owner/..", "https://github.com/o/r", "owner/repo?x", "owner/repo/extra"])
def test_repository_validation(value):
    with pytest.raises(ValueError):
        repository_name(value)


def test_pagination_not_silently_truncated():
    class Pages(GitHubAPI):
        def request(self, method, path, data=None):
            return list(range(100)) if path.endswith("&page=1") else [100]
    assert len(Pages().pages("/repos/o/r/issues?state=open")) == 101


def test_lightweight_mcp_lifecycle_without_database(tmp_path):
    client = TaskTools("owner/repo", tmp_path, api=FakeAPI())
    messages = [
        {"id": 1, "method": "initialize"},
        {"method": "notifications/initialized"},
        {"id": 2, "method": "tools/list"},
        {"id": 3, "method": "tools/call", "params": {"name": "list_tasks", "arguments": {}}},
        {"id": 4, "method": "tools/call", "params": {"name": "report_progress", "arguments": {}}},
    ]
    output = io.StringIO()
    serve_client(client, "instructions", io.StringIO("\n".join(map(json.dumps, messages))), output)
    responses = [json.loads(x) for x in output.getvalue().splitlines()]
    assert len(responses[1]["result"]["tools"]) == 4
    assert not responses[2]["result"]["isError"]
    assert responses[3]["result"]["isError"]
    assert not list(tmp_path.iterdir())


def test_unknown_write_outcome_is_not_replayed_or_recorded_as_success(tmp_path, monkeypatch):
    from urllib.error import URLError
    requests = []
    def fail(request, **kwargs):
        requests.append(request)
        raise URLError("private-token-must-not-be-printed")
    monkeypatch.setattr("agent_knowledge.github_tasks.urlopen", fail)
    api = GitHubAPI("private-token-must-not-be-printed")
    with pytest.raises(GitHubError, match="write outcome uncertain") as error:
        api.request("POST", "/repos/owner/repo/issues/1/comments", {"body": "progress"})
    assert len(requests) == 1
    assert "private-token-must-not-be-printed" not in str(error.value)


def test_progress_failure_never_creates_success_receipt(tmp_path):
    class FailedWrite(FakeAPI):
        def request(self, method, path, data=None):
            if method == "POST":
                raise GitHubError("write outcome uncertain")
            return super().request(method, path, data)
    client = TaskTools("owner/repo", tmp_path, api=FailedWrite(), allow_writes=True)
    with pytest.raises(GitHubError):
        client.report_progress(1, "done", "worker", "device", "Completed")
    assert not list(tmp_path.iterdir())


def test_standalone_cli_uses_utf8_in_non_utf8_environment():
    import os
    import subprocess
    import sys
    script = "from agent_knowledge import github_tasks as m; m.TaskTools.list_tasks=lambda self: {'title': '\\u4efb\\u52a1'}; raise SystemExit(m.main(['--repo','owner/repo','call','list_tasks']))"
    process = subprocess.run([sys.executable, "-c", script], input=b"{}", capture_output=True,
                             env=dict(os.environ, PYTHONIOENCODING="ascii"), timeout=15)
    assert process.returncode == 0, process.stderr.decode("utf-8")
    assert json.loads(process.stdout.decode("utf-8"))["title"] == "\u4efb\u52a1"


def test_empty_success_response_is_not_an_uncertain_write(monkeypatch):
    class EmptyResponse:
        def __enter__(self):
            return self
        def __exit__(self, *args):
            return False
        def read(self, maximum):
            return b""
    monkeypatch.setattr("agent_knowledge.github_tasks.urlopen", lambda *args, **kwargs: EmptyResponse())
    assert GitHubAPI("token").request("PATCH", "/repos/owner/repo/actions/variables/MODEL", {"value": "provider/model"}) is None
