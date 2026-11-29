"""Client argv/preflight contracts do not require installed CLIs or provider requests."""

import copy
import json

import pytest

from agent_knowledge.adapters import CLIENT_KINDS, help_command, invocation
from agent_knowledge.coordinator import observed_tokens, parse_output, preflight, validate_config
from agent_knowledge.errors import KnowledgeError


def config(tmp_path, author="codex", reviewer="claude"):
    return dict(state="state.sqlite", source=str(tmp_path), space_id="s", task="audit",
                author=dict(kind=author, command=[author], cwd=str(tmp_path)),
                reviewer=dict(kind=reviewer, command=[reviewer], cwd=str(tmp_path)))


@pytest.mark.parametrize("kind", sorted(CLIENT_KINDS))
def test_argv_and_help_contract(tmp_path, kind):
    value = config(tmp_path, author=kind)
    validate_config(value)
    client = value["author"]
    before = copy.deepcopy(client)
    prompt = 'Read-only audit with "quotes", $(), spaces and Unicode: 检查'
    argv, stdin = invocation(client, prompt)
    assert client == before
    assert isinstance(argv, list) and all(isinstance(a, str) for a in argv)
    if kind in {"codex", "deepseek"}:
        assert stdin == prompt and prompt not in argv
        assert "--json" in argv and argv[-1] == "-"
    else:
        assert stdin == "" and argv[-1] == prompt
        assert ("--format" if kind == "opencode" else "--output-format") in argv
    if kind == "opencode":
        assert argv[1:3] == ["run", "--standalone"]
        assert argv[-4:-1] == ["--format", "json", "--"]
    if kind == "codex":
        assert argv[1] == "exec" and argv[argv.index("--sandbox") + 1] == "read-only"
    if kind == "claude":
        assert argv[argv.index("--permission-mode") + 1] == "dontAsk"
    command, required = help_command(client)
    assert command[-1] == "--help" and required


@pytest.mark.parametrize("kind", sorted(CLIENT_KINDS))
def test_preflight_is_no_model_and_checks_installed_help(tmp_path, monkeypatch, kind):
    calls = []
    def run(argv, cwd, prompt, timeout, **kwargs):
        calls.append(argv)
        assert prompt == "" and argv[-1] in {"--help", "--version"}
        required = help_command(config(tmp_path, author=kind)["author"])[1]
        return dict(stdout=" ".join(required), stderr="", exit_code=0)
    monkeypatch.setattr("agent_knowledge.coordinator.run_process", run)
    checks = preflight(config(tmp_path, kind, kind))
    assert len(calls) == 4 and all(c["available"] for c in checks.values())
    assert not any(c["authentication_verified"] or c["mcp_verified"] for c in checks.values())


@pytest.mark.parametrize("kind,args", [("codex", ["--resume"]), ("claude", ["-r", "old"]),
    ("claude", ["--permission-mode=bypassPermissions"]), ("antigravity", ["--remote-agent"]),
    ("deepseek", ["--session-id", "old"]), ("codex", ["--dangerously-bypass-approvals-and-sandbox"]),
    ("codex", ["resume", "old"])])
def test_unsafe_or_implicit_session_modes_rejected(tmp_path, kind, args):
    value = config(tmp_path, kind)
    value["author"]["args"] = args
    with pytest.raises(KnowledgeError):
        validate_config(value)


def test_codex_and_claude_session_usage_extraction():
    codex = parse_output('{"type":"thread.started","thread_id":"cx"}\n{"type":"turn.completed","usage":{"input_tokens":3,"output_tokens":2}}')
    claude = parse_output(json.dumps(dict(type="result", session_id="cc", usage=dict(input_tokens=4, output_tokens=2))))
    assert codex["client_run_ids"] == ["cx"] and claude["client_run_ids"] == ["cc"]
    assert codex["usage"][0]["input_tokens"] == 3
    assert observed_tokens(codex) == 5 and observed_tokens(claude) == 6


@pytest.mark.parametrize("entry", ["dsh.cmd", "claude.bat", "launcher.ps1"])
def test_shell_launchers_rejected_before_execution(tmp_path, entry):
    value = config(tmp_path)
    value["author"]["command"] = [entry]
    with pytest.raises(KnowledgeError):
        validate_config(value)


def test_probe_does_not_accept_echoed_prompt_as_a_response():
    from scripts.check_clients import MARKER, response_text
    assert response_text("codex", {"events": [{"type": "user", "text": MARKER}]}) == ""
    assert response_text("deepseek", {"events": [{"type": "final", "text": MARKER}]}) == MARKER


@pytest.mark.parametrize("args", [["--session", "old"], ["-s", "old"], ["-c"], ["--fork"],
    ["--attach=x"], ["--server", "http://localhost"], ["--auto"], ["--command", "custom"],
    ["--dir", "elsewhere"], ["--format=text"], ["--worktree"], ["--"], ["run"],
    ["--model"], ["--model="], ["--model", "--auto"], ["--agent=--auto"]])
def test_opencode_cannot_replace_fresh_local_foreground_contract(tmp_path, args):
    value = config(tmp_path, "opencode")
    value["author"]["args"] = args
    with pytest.raises(KnowledgeError):
        validate_config(value)


def test_opencode_literal_prompt_usage_and_marker(tmp_path):
    from scripts.check_clients import MARKER, response_text
    value = config(tmp_path, "opencode")
    value["author"]["args"] = ["--model=provider/model", "--agent", "reviewer", "--title", "audit"]
    validate_config(value)
    prompt = '--auto "$()" 检查'
    argv, stdin = invocation(value["author"], prompt)
    assert argv[-2:] == ["--", prompt] and stdin == ""
    events = [dict(type="text", sessionID="oc", part=dict(type="text", text=MARKER)),
              dict(type="step_finish", sessionID="oc", part=dict(type="step-finish",
                   sessionID="oc", tokens=dict(total=20, input=3, output=2, reasoning=1,
                                                cache=dict(read=15, write=0))))]
    output = parse_output("\n".join(json.dumps(e) for e in events))
    assert output["client_run_ids"] == ["oc"] and observed_tokens(output) == 20
    assert output["usage"] == [events[1]["part"]["tokens"]]
    assert response_text("opencode", output) == MARKER
    assert response_text("opencode", {"events": [dict(type="user", part=dict(type="text", text=MARKER))]}) == ""
    del events[1]["part"]["tokens"]["total"]
    assert observed_tokens(parse_output(json.dumps(events))) == 20
    assert observed_tokens(parse_output(json.dumps(events[:1]))) == 0
