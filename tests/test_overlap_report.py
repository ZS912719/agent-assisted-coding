import json
import subprocess
import sys
from pathlib import Path

import pytest

from agent_knowledge.overlap import prepare, run_review
from agent_knowledge.overlap_report import ReportTools
from test_overlap import response, source


def prepared(source, tmp_path):
    checkout, base, head = source
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    request, manifest = prepare(checkout, "owner/repo", "pr", base, head, {}, workspace)
    return request, manifest, workspace


def test_report_sink_validates_and_is_idempotent(source, tmp_path):
    request, manifest, workspace = prepared(source, tmp_path)
    output = workspace / "accepted-report.json"
    client = ReportTools(request, manifest, output)
    report = response(request)
    first = client.call("submit_report", {"report": report})
    assert first["accepted"] and first == client.call("submit_report", {"report": report})
    altered = response(request)
    altered["summary"] = "Different conclusion"
    with pytest.raises(ValueError, match="different report"):
        client.call("submit_report", {"report": altered})
    assert json.loads(output.read_text())["summary"] == report["summary"]


@pytest.mark.parametrize("corruption", ["binding", "evidence", "path_argument"])
def test_report_sink_cannot_write_invalid_or_retargeted_reports(source, tmp_path, corruption):
    request, manifest, workspace = prepared(source, tmp_path)
    output = workspace / "accepted-report.json"
    report = response(request)
    arguments = {"report": report}
    if corruption == "binding":
        report["head_sha"] = "wrong"
    elif corruption == "evidence":
        report["findings"][0]["evidence"][0]["line"] = 9999
    else:
        arguments["output"] = "outside.json"
    with pytest.raises(ValueError):
        ReportTools(request, manifest, output).call("submit_report", arguments)
    assert not output.exists()


def test_report_sink_redacts_known_credentials(source, tmp_path, monkeypatch):
    request, manifest, workspace = prepared(source, tmp_path)
    monkeypatch.setenv("REPORT_TEST_API_KEY", "private-report-secret")
    report = response(request)
    report["summary"] = "Accidental text private-report-secret"
    output = workspace / "accepted-report.json"
    ReportTools(request, manifest, output).call("submit_report", {"report": report})
    assert "private-report-secret" not in output.read_text()
    assert "REDACTED" in output.read_text()


def test_direct_tool_submission_survives_extra_prose_and_records_source(source, tmp_path, monkeypatch):
    checkout, base, head = source
    monkeypatch.setenv("TEST_API_KEY", "private-key")
    destination = tmp_path / "run"

    def transport(api_base, api_key, payload, timeout):
        request = json.loads((destination / "request.json").read_text())
        return {"choices": [{"finish_reason": "tool_calls", "message": {
            "role": "assistant", "content": "Report submitted successfully.",
            "tool_calls": [{"id": "call_submit", "type": "function",
                            "function": {"name": "submit_report", "arguments": json.dumps({"report": response(request)})}}]}}]}

    report = run_review(checkout, "owner/repo", "pr", base, head, {},
                        {"model": "deepseek-flash", "key_env": "TEST_API_KEY"}, destination, transport=transport)
    assert report["status"] == "possible_overlap"
    assert json.loads((destination / "report-source.json").read_text())["source"] == "validated_tool_call"


def test_standalone_overlap_report_stdio_sink(source, tmp_path):
    request, manifest, workspace = prepared(source, tmp_path)
    messages = [{"id": 1, "method": "initialize"}, {"method": "notifications/initialized"},
                {"id": 2, "method": "tools/list"}, {"id": 3, "method": "tools/call", "params": {
                    "name": "submit_report", "arguments": {"report": response(request)}}}]
    process = subprocess.run(
        [sys.executable, "-m", "agent_knowledge.overlap_report", "--request", str(workspace / "request.json"),
         "--manifest", str(workspace / "manifest.json"), "--output", str(workspace / "accepted-report.json")],
        input="\n".join(map(json.dumps, messages)) + "\n", capture_output=True, encoding="utf-8", timeout=30)
    assert process.returncode == 0, process.stderr
    replies = [json.loads(line) for line in process.stdout.splitlines()]
    assert len(replies[1]["result"]["tools"]) == 1
    assert not replies[2]["result"]["isError"]
    assert json.loads(replies[2]["result"]["content"][0]["text"])["accepted"]


def test_timeout_never_accepts_a_report_as_clean_completion(source, tmp_path, monkeypatch):
    checkout, base, head = source
    monkeypatch.setenv("TEST_API_KEY", "private-key")
    destination = tmp_path / "run"

    def transport(api_base, api_key, payload, timeout):
        if payload["messages"][-1]["role"] == "user":
            request = json.loads((destination / "request.json").read_text())
            return {"choices": [{"finish_reason": "tool_calls", "message": {
                "role": "assistant", "content": "",
                "tool_calls": [{"id": "call_1", "type": "function",
                                "function": {"name": "list_files", "arguments": json.dumps({"side": "base"})}}]}}]}
        raise TimeoutError("DeepSeek API request timed out")

    report = run_review(checkout, "owner/repo", "pr", base, head, {},
                        {"model": "deepseek-flash", "key_env": "TEST_API_KEY"}, destination, transport=transport)
    assert report["status"] == "incomplete"
