import json
import subprocess
from pathlib import Path

import pytest

from agent_knowledge.overlap import SnapshotTools, parse_json_content, prepare, run_review, validate_report


@pytest.fixture
def source(tmp_path):
    checkout = tmp_path / "source"
    checkout.mkdir()

    def command(*args):
        result = subprocess.run(["git", "-C", str(checkout), *args], capture_output=True, text=True, timeout=15)
        assert result.returncode == 0, result.stderr
        return result.stdout.strip()

    command("init")
    (checkout / "source.py").write_text("def existing():\n    return 1\n")
    (checkout / "opencode.json").write_text('{"plugins": ["untrusted"]}')
    (checkout / ".gitattributes").write_text("source.py export-ignore\n")
    command("add", ".")
    command("-c", "user.name=Test", "-c", "user.email=test@example.com", "commit", "-m", "test: base")
    base = command("rev-parse", "HEAD")
    (checkout / "source.py").write_text("def existing():\n    return 1\n\ndef repeated():\n    return 1\n")
    command("add", ".")
    command("-c", "user.name=Test", "-c", "user.email=test@example.com", "commit", "-m", "test: head")
    return checkout, base, command("rev-parse", "HEAD")


def response(request, status="possible_overlap"):
    result = {key: request[key] for key in ("schema_version", "repository", "mode", "base_sha", "head_sha", "subject_digest")}
    result.update(status=status, summary="Possible repeated behavior", checked_scope=["source.py"], limitations=["No tests run"], findings=[])
    if status == "possible_overlap":
        result["findings"] = [{"title": "Repeated return value", "shared_behavior": "Returns 1", "differences": "Different entry point",
            "recommendation": "needs_review", "evidence": [{"side": "base", "path": "source.py", "line": 1},
            {"side": "head", "path": "source.py", "line": 4}], "related_urls": []}]
    return result


def test_snapshot_is_immutable_text_not_executable_config(source, tmp_path):
    checkout, base, head = source
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    (checkout / "source.py").write_text("uncommitted change")
    request, manifest = prepare(checkout, "owner/repo", "pr", base, head, {"title": "Task"}, workspace)
    assert request["base_sha"] == base and request["head_sha"] == head
    assert "def repeated" in (workspace / "head/source.py.txt").read_text()
    assert (workspace / "head/opencode.json.txt").exists()
    assert not (workspace / "head/opencode.json").exists()
    assert manifest["base"]["files"]["source.py"] == 2
    assert validate_report(response(request), request, manifest)["status"] == "possible_overlap"


@pytest.mark.parametrize("corruption", ["revision", "digest", "line", "missing_base", "scope", "no_evidence", "contradiction"])
def test_report_rejects_unverifiable_claims(source, tmp_path, corruption):
    checkout, base, head = source
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    request, manifest = prepare(checkout, "owner/repo", "pr", base, head, {}, workspace)
    report = response(request)
    if corruption == "revision":
        report["head_sha"] = base
    elif corruption == "digest":
        report["subject_digest"] = "wrong"
    elif corruption == "line":
        report["findings"][0]["evidence"][0]["line"] = 999
    elif corruption == "missing_base":
        report["findings"][0]["evidence"] = [{"side": "head", "path": "source.py", "line": 1}]
    elif corruption == "scope":
        report["checked_scope"] = ["missing.py"]
    elif corruption == "no_evidence":
        report["findings"][0]["evidence"] = []
    else:
        report["status"] = "no_overlap_found"
    with pytest.raises(ValueError):
        validate_report(report, request, manifest)


def test_direct_api_tool_loop_preserves_reasoning_and_isolates_github_token(source, tmp_path, monkeypatch):
    checkout, base, head = source
    monkeypatch.setenv("TEST_API_KEY", "provider-secret-value")
    monkeypatch.setenv("GITHUB_TOKEN", "must-not-reach-model")
    monkeypatch.setenv("GH_TOKEN", "must-not-reach-model-either")
    seen_calls = []

    def transport(api_base, api_key, payload, timeout):
        assert api_base == "https://api.deepseek.com"
        assert api_key == "provider-secret-value"
        assert timeout > 0
        serialized = json.dumps(payload)
        assert "must-not-reach-model" not in serialized
        seen_calls.append(json.loads(serialized))
        step = len(seen_calls)
        if step == 1:
            return {"choices": [{"finish_reason": "tool_calls", "message": {
                "role": "assistant", "content": "", "reasoning_content": "thought-step-1",
                "tool_calls": [{"id": "call_1", "type": "function",
                                "function": {"name": "list_files", "arguments": json.dumps({"side": "base"})}}]}}]}
        if step == 2:
            assert seen_calls[-1]["messages"][-2]["reasoning_content"] == "thought-step-1"
            return {"choices": [{"finish_reason": "tool_calls", "message": {
                "role": "assistant", "content": "", "reasoning_content": "thought-step-2",
                "tool_calls": [{"id": "call_2", "type": "function",
                                "function": {"name": "read_file", "arguments": json.dumps({"side": "head", "path": "source.py", "start_line": 1, "end_line": 10})}}]}}]}
        if step == 3:
            assert seen_calls[-1]["messages"][-2]["reasoning_content"] == "thought-step-2"
            return {"choices": [{"finish_reason": "tool_calls", "message": {
                "role": "assistant", "content": "", "reasoning_content": "thought-step-3",
                "tool_calls": [{"id": "call_3", "type": "function",
                                "function": {"name": "grep_files", "arguments": json.dumps({"side": "head", "pattern": "repeated"})}}]}}]}
        request = json.loads((tmp_path / "run/request.json").read_text())
        assert seen_calls[-1]["messages"][-2]["reasoning_content"] == "thought-step-3"
        return {"usage": {"total_tokens": 120}, "choices": [{"finish_reason": "tool_calls", "message": {
            "role": "assistant", "content": "", "reasoning_content": "thought-step-4",
            "tool_calls": [{"id": "call_4", "type": "function",
                            "function": {"name": "submit_report", "arguments": json.dumps({"report": response(request)})}}]}}]}

    destination = tmp_path / "run"
    report = run_review(checkout, "owner/repo", "pr", base, head, {},
                        {"model": "deepseek-flash", "api_base": "https://api.deepseek.com/", "key_env": "TEST_API_KEY"},
                        destination, transport=transport)
    assert report["status"] == "possible_overlap"
    assert len(seen_calls) == 4
    assert json.loads((destination / "report-source.json").read_text()) == {"source": "validated_tool_call"}
    assert f"/blob/{base}/source.py#L1" in (destination / "summary.md").read_text()
    diagnostics = json.loads((destination / "response-format.json").read_text())
    assert diagnostics["steps"] == 4
    assert diagnostics["tool_calls_by_name"] == {"list_files": 1, "read_file": 1, "grep_files": 1, "submit_report": 1}
    for receipt_name in ("report.json", "execution.json", "response-format.json"):
        text = (destination / receipt_name).read_text()
        assert "provider-secret-value" not in text
        assert "thought-step-" not in text


def test_snapshot_tools_refuse_path_traversal_and_unlisted_files(source, tmp_path):
    checkout, base, head = source
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    (tmp_path / "outside.txt").write_text("top-secret")
    request, manifest = prepare(checkout, "owner/repo", "pr", base, head, {}, workspace)
    tools = SnapshotTools(workspace, request, manifest)
    assert tools.call("list_files", {"side": "base"})["files"] == [".gitattributes", "opencode.json", "source.py"]
    assert "4: def repeated():" in tools.call("read_file", {"side": "head", "path": "source.py"})["content"]
    assert tools.call("grep_files", {"side": "head", "pattern": "repeated"})["matches"][0]["line"] == 4
    for bad_path in ("../outside.txt", "missing.py", "source.py.txt", "/etc/passwd"):
        with pytest.raises(ValueError):
            tools.call("read_file", {"side": "base", "path": bad_path})


@pytest.mark.parametrize("failure", ["http_error", "timeout", "malformed_json", "step_limit", "missing_key", "slash_model", "insecure_api_base"])
def test_direct_api_failure_modes_return_incomplete_without_retry(source, tmp_path, monkeypatch, failure):
    checkout, base, head = source
    if failure == "missing_key":
        monkeypatch.delenv("TEST_API_KEY", raising=False)
    else:
        monkeypatch.setenv("TEST_API_KEY", "provider-secret-value")
    calls = []

    def transport(api_base, api_key, payload, timeout):
        calls.append(len(calls) + 1)
        if failure == "http_error":
            raise ValueError("DeepSeek API HTTP 401; inspect API key provider-secret-value")
        if failure == "timeout":
            raise TimeoutError("DeepSeek API request timed out")
        if failure == "malformed_json":
            return {"choices": [{"finish_reason": "stop", "message": {"role": "assistant", "content": "not json"}}]}
        return {"choices": [{"finish_reason": "tool_calls", "message": {
            "role": "assistant", "content": "", "reasoning_content": "private-thought",
            "tool_calls": [{"id": f"call_{len(calls)}", "type": "function",
                            "function": {"name": "list_files", "arguments": json.dumps({"side": "base"})}}]}}]}

    config = {"model": "deepseek/deepseek-flash" if failure == "slash_model" else "deepseek-flash",
              "api_base": "http://api.deepseek.com" if failure == "insecure_api_base" else "https://api.deepseek.com",
              "key_env": "TEST_API_KEY", "max_steps": 2}
    destination = tmp_path / "run"
    report = run_review(checkout, "owner/repo", "pr", base, head, {}, config, destination, transport=transport)
    assert report["status"] == "incomplete"
    assert "provider-secret-value" not in (destination / "report.json").read_text()
    assert "private-thought" not in (destination / "response-format.json").read_text()
    if failure in {"missing_key", "slash_model", "insecure_api_base"}:
        assert calls == []
    elif failure in {"http_error", "timeout", "malformed_json"}:
        assert len(calls) == 1
    else:
        assert len(calls) == 2


def test_task_mode_pins_only_base_and_destination_cannot_overwrite(source, tmp_path, monkeypatch):
    checkout, base, head = source
    monkeypatch.delenv("MISSING_API_KEY", raising=False)
    report = run_review(checkout, "owner/repo", "task", base, head, {"goal": "Task"},
                        {"model": "deepseek-flash", "key_env": "MISSING_API_KEY"}, tmp_path / "run")
    assert report["base_sha"] == report["head_sha"] == base
    assert report["status"] == "incomplete"
    with pytest.raises(FileExistsError):
        run_review(checkout, "owner/repo", "task", base, head, {}, {}, tmp_path / "run")


def test_parse_json_content_handles_fences_and_rejects_prose():
    assert parse_json_content('```json\r\n{"status": "incomplete"}\r\n```') == {"status": "incomplete"}
    assert parse_json_content('{"status": "no_overlap_found"}') == {"status": "no_overlap_found"}
    with pytest.raises(ValueError, match="not a JSON report"):
        parse_json_content("Unable to finish review")
