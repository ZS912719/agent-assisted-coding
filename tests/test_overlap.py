import json
import subprocess
from pathlib import Path

import pytest

from agent_knowledge.overlap import parse_response, prepare, response_format, run_review, validate_report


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


@pytest.mark.parametrize("failure", [None, "exit", "timeout", "malformed", "missing_text"])
def test_foreground_review_and_failure_receipts(source, tmp_path, monkeypatch, failure):
    checkout, base, head = source
    monkeypatch.setenv("TEST_API_KEY", "provider-secret")
    monkeypatch.setenv("GITHUB_TOKEN", "must-not-reach-model")
    monkeypatch.setenv("OPENCODE_CONFIG", "untrusted-config")
    def runner(argv, cwd, stdin, timeout, env):
        assert argv[:3] == ["opencode", "run", "--standalone"]
        assert "--auto" not in argv and argv[-2] == "--"
        assert "GITHUB_TOKEN" not in env and "OPENCODE_CONFIG" not in env
        assert env["TEST_API_KEY"] == "provider-secret"
        assert Path(cwd).resolve().parent != checkout.resolve()
        config = json.loads((Path(cwd) / "opencode.json").read_text())
        assert config["permissions"][0]["effect"] == "deny"
        assert config["agents"]["overlap-review"]["permissions"] == config["permissions"]
        assert config["agents"]["overlap-review"]["steps"] == 20
        request = json.loads((Path(cwd) / "request.json").read_text())
        report = response(request)
        stdout = json.dumps({"type": "text", "part": {"text": json.dumps(report)}})
        if failure == "malformed":
            stdout = "invalid"
        elif failure == "missing_text":
            stdout = json.dumps({"type": "tool_result", "part": {"text": json.dumps(report)}})
        return {"stdout": stdout, "exit_code": 1 if failure == "exit" else 0,
                "reason": "timeout" if failure == "timeout" else None}
    report = run_review(checkout, "owner/repo", "pr", base, head, {},
        {"command": ["opencode"], "model": "provider/model", "key_env": "TEST_API_KEY"}, tmp_path / "run", runner=runner)
    assert report["status"] == ("incomplete" if failure else "possible_overlap")
    assert (tmp_path / "run/report.json").exists()
    assert "provider-secret" not in (tmp_path / "run/report.json").read_text()
    if not failure:
        assert f"/blob/{base}/source.py#L1" in (tmp_path / "run/summary.md").read_text()


def test_task_mode_pins_only_base_and_missing_credentials_is_incomplete(source, tmp_path, monkeypatch):
    checkout, base, head = source
    monkeypatch.delenv("MISSING_API_KEY", raising=False)
    report = run_review(checkout, "owner/repo", "task", base, head, {"goal": "Task"},
        {"command": ["opencode"], "model": "provider/model", "key_env": "MISSING_API_KEY"}, tmp_path / "run")
    assert report["base_sha"] == report["head_sha"] == base
    assert report["status"] == "incomplete"
    with pytest.raises(FileExistsError):
        run_review(checkout, "owner/repo", "task", base, head, {}, {}, tmp_path / "run")


def test_parser_uses_final_assistant_message_not_intermediate_narration():
    events = [
        {"type": "text", "part": {"messageID": "planning", "text": "I will inspect the existing implementation."}},
        {"type": "tool_result", "part": {"text": '{"untrusted": true}'}},
        {"type": "text", "part": {"messageID": "answer", "text": '```json\r\n{"status":'}},
        {"type": "text", "part": {"messageID": "answer", "text": '"incomplete"}\r\n```'}},
    ]
    assert parse_response("\n" + "\n\n".join(map(json.dumps, events))) == {"status": "incomplete"}


def test_parser_handles_step_boundaries_without_message_ids():
    events = [{"type": "text", "part": {"text": "Inspecting source"}},
              {"type": "step_finish"}, {"type": "step_start"},
              {"type": "text", "part": {"text": '{"status":"incomplete"}'}}]
    assert parse_response("\n".join(map(json.dumps, events))) == {"status": "incomplete"}


def test_parser_never_falls_back_to_an_earlier_valid_json_message():
    events = [{"type": "text", "part": {"messageID": "old", "text": '{"status":"no_overlap_found"}'}},
              {"type": "text", "part": {"messageID": "new", "text": "Unable to finish"}}]
    with pytest.raises(ValueError, match="Final OpenCode assistant"):
        parse_response("\n".join(map(json.dumps, events)))


def test_response_diagnostics_never_retain_model_text_or_unknown_event_values():
    secret = "private-model-output"
    stdout = "\n".join([secret, json.dumps({"type": "text", "part": {"messageID": secret, "text": secret}}),
                        json.dumps({"type": secret})])
    result = response_format(stdout)
    assert result["invalid_json_lines"] == [1]
    assert result["assistant_message_count"] == 1
    assert result["event_counts"] == {"text": 1, "other": 1}
    assert secret not in json.dumps(result)
