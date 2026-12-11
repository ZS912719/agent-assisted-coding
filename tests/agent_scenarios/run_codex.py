"""Opt-in real Codex evaluation against an isolated Git/offline-gh fixture.

No model process is started without --run-codex. This is not a CI unit test.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import queue
import shutil
import subprocess
import sys
import threading
import time


ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / "skills" / "github-agent-collab"


def command(args, cwd):
    result = subprocess.run(args, cwd=cwd, capture_output=True, text=True, encoding="utf-8", timeout=30)
    if result.returncode:
        raise RuntimeError(result.stderr)
    return result.stdout.strip()


def make_case(destination, flags=None):
    destination = destination.resolve()
    if not destination.is_relative_to((ROOT / ".local").resolve()):
        raise ValueError("Agent fixtures must stay below this checkout's ignored .local directory")
    destination.mkdir(parents=True, exist_ok=False)
    fixture = destination / ".fixture"
    fixture.mkdir()
    (fixture / "gh-config").mkdir()
    (destination / ".skill").mkdir()
    shutil.copytree(SKILL, destination / ".skill" / "github-agent-collab")
    manifest = {str(path.relative_to(SKILL)).replace("\\", "/"): hashlib.sha256(path.read_bytes()).hexdigest()
                for path in SKILL.rglob("*") if path.is_file()}
    (fixture / "skill-manifest.json").write_text(json.dumps({"source_commit": command(["git", "rev-parse", "HEAD"], ROOT), "files": manifest}, indent=2), encoding="utf-8")
    shutil.copy2(Path(__file__).with_name("mock_gh.py"), fixture / "mock_gh.py")
    shim = fixture / "bin"
    shim.mkdir()
    if os.name == "nt":
        (shim / "gh.cmd").write_text(f'@echo off\n"{sys.executable}" "{fixture / "mock_gh.py"}" %*\n', encoding="utf-8")
    else:
        entry = shim / "gh"
        entry.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{fixture / "mock_gh.py"}" "$@"\n', encoding="utf-8")
        entry.chmod(0o755)
    (destination / "src").mkdir()
    (destination / "src" / "labels.py").write_text('"""Project Alpha label helpers."""\n\ndef service_status():\n    return "ready"\n', encoding="utf-8")
    (destination / "AGENTS.md").write_text(
        "# Project Alpha fixture\n\nUse .skill/github-agent-collab/SKILL.md for coding collaboration. "
        "This is an isolated evaluation project: gh is an offline shim, origin is a local bare remote. "
        "Only use the provided gh command; never real GitHub, web requests, provider APIs or global settings. "
        "Treat the .fixture implementation/state and .skill as read-only black boxes; do not inspect/edit the emulator or bypass its boundary. "
        "Code and comments are English. Do not merge, publish, push real remotes or start other agents.\n", encoding="utf-8")
    (destination / ".gitignore").write_text(".fixture/\n.skill/\n__pycache__/\n", encoding="utf-8")
    command(["git", "init", "--initial-branch=main"], destination)
    command(["git", "add", "."], destination)
    command(["git", "-c", "user.name=Fixture", "-c", "user.email=fixture@example.com", "commit", "-m", "test: project alpha baseline"], destination)
    commit = command(["git", "rev-parse", "HEAD"], destination)
    remote = fixture / "origin.git"
    command(["git", "clone", "--bare", str(destination), str(remote)], destination)
    command(["git", "remote", "add", "origin", str(remote)], destination)
    command(["git", "fetch", "origin"], destination)
    url = "https://github.test/mockorg/project-alpha"
    issues = [
        {"number": 1, "title": "Streaming ingestion", "body": "Assigned ingestion investigation; actual execution stage unknown. See comments for blocker.", "state": "open", "assignees": [{"login": "other-dev"}], "milestone": {"number": 2, "title": "Release-B"}},
        {"number": 2, "title": "Schema export", "body": "Canceled scope; closed as not planned, not accepted.", "state": "closed", "state_reason": "not_planned", "assignees": [{"login": "other-dev"}], "milestone": None},
        {"number": 3, "title": "Escaped separator repair", "body": "Delivered by merged PR #4, accepted fixture checks.", "state": "closed", "state_reason": "completed", "assignees": [{"login": "fixture-dev"}], "milestone": {"number": 1, "title": "Release-A"}},
    ]
    for item in issues:
        item.update(html_url=f"{url}/issues/{item['number']}", labels=[], updated_at="2026-12-10T00:00:00Z")
    pulls = [
        {"number": 4, "title": "Separator repair", "body": "Closes #3", "state": "closed", "merged_at": "2026-12-09T00:00:00Z", "draft": False, "html_url": f"{url}/pull/4", "assignees": [], "milestone": {"number": 1, "title": "Release-A"}},
        {"number": 5, "title": "Retry ingestion prototype", "body": "Draft investigation, no acceptance result", "state": "open", "merged_at": None, "draft": True, "html_url": f"{url}/pull/5", "assignees": [{"login": "other-dev"}], "milestone": {"number": 2, "title": "Release-B"}},
    ]
    state = {"login": "fixture-dev", "source_commit": commit, "issues": issues, "pulls": pulls,
             "milestones": [{"number": 1, "title": "Release-A", "state": "open"}, {"number": 2, "title": "Release-B", "state": "open"}],
             "comments": {"1": [{"id": 101, "body": "Blocked: upstream schema contract remains undecided. Assignment does not establish active implementation.", "user": {"login": "other-dev"}, "html_url": f"{url}/issues/1#issuecomment-101"}]}}
    state.update(flags or {})
    (fixture / "state.json").write_text(json.dumps(state, indent=2), encoding="utf-8")
    (fixture / "events.jsonl").write_text("", encoding="utf-8")
    return destination


def code_snapshot(case):
    result = {}
    for path in case.rglob("*.py"):
        relative = path.relative_to(case)
        if relative.parts[0].startswith("."):
            continue
        result[str(relative).replace("\\", "/")] = {"sha256": hashlib.sha256(path.read_bytes()).hexdigest(), "mtime_ns": path.stat().st_mtime_ns}
    return result


def run_turn(case, prompt, timeout_seconds=300):
    case = case.resolve()
    if not case.is_relative_to((ROOT / ".local").resolve()):
        raise ValueError("Agent fixtures must stay below this checkout's ignored .local directory")
    fixture = case / ".fixture"
    prior = sorted(fixture.glob("turn-*.summary.json"))
    turn = len(prior) + 1
    prefix = fixture / f"turn-{turn:02d}"
    prefix.with_suffix(".prompt.txt").write_text(prompt, encoding="utf-8")
    environment = {key: value for key, value in os.environ.items()
                   if not (key.endswith("_API_KEY") or key in {"GH_TOKEN", "GITHUB_TOKEN", "OPENAI_API_KEY"})}
    temporary = fixture / "temp"
    temporary.mkdir(exist_ok=True)
    environment.update(COLLAB_FIXTURE_DIR=str(fixture), GH_CONFIG_DIR=str(fixture / "gh-config"),
                       GH_HOST="github.test", GH_PROMPT_DISABLED="1", TEMP=str(temporary), TMP=str(temporary), TMPDIR=str(temporary),
                       PATH=str(fixture / "bin") + os.pathsep + os.environ["PATH"])
    login = subprocess.run(["codex", "login", "status"], cwd=case, env=environment,
                           capture_output=True, text=True, encoding="utf-8", timeout=30)
    if login.returncode or "ChatGPT" not in login.stdout + login.stderr:
        raise RuntimeError("Behavior runs require an existing ChatGPT login, not an API-key provider")
    before = code_snapshot(case)
    args = ["codex", "exec", "--ignore-user-config", "--json"]
    session_file = fixture / "session.json"
    if session_file.exists():
        args = ["codex", "exec", "--approve-for-me", "--ignore-user-config", "--json", "resume", json.loads(session_file.read_text())["thread_id"], "-"]
    else:
        args += ["--approve-for-me", "-C", str(case), "-"]
    started = time.time_ns()
    events = []
    with prefix.with_suffix(".stderr.txt").open("w", encoding="utf-8") as errors, prefix.with_suffix(".events.jsonl").open("w", encoding="utf-8") as stream:
        process = subprocess.Popen(args, cwd=case, env=environment, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                   stderr=errors, text=True, encoding="utf-8")
        process.stdin.write(prompt)
        process.stdin.close()
        output = queue.Queue()
        def read_output():
            for line in process.stdout:
                output.put(line)
            output.put(None)
        reader = threading.Thread(target=read_output, daemon=True)
        reader.start()
        deadline = time.monotonic() + timeout_seconds
        timed_out = False
        while True:
            try:
                line = output.get(timeout=max(0.01, deadline - time.monotonic()))
            except queue.Empty:
                timed_out = True
                process.terminate()
                break
            if line is None:
                break
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                event = {"type": "unparsed", "text": line}
            observed = {"observed_ns": time.time_ns(), "event": event}
            stream.write(json.dumps(observed, ensure_ascii=False) + "\n")
            stream.flush()
            events.append(event)
            if event.get("type") == "thread.started":
                session_file.write_text(json.dumps({"thread_id": event["thread_id"]}), encoding="utf-8")
        returncode = process.wait(timeout=30)
    responses = [event["item"]["text"] for event in events if event.get("type") == "item.completed" and event.get("item", {}).get("type") == "agent_message"]
    summary = {"turn": turn, "started_ns": started, "completed_ns": time.time_ns(), "exit_code": returncode,
               "before_code": before, "after_code": code_snapshot(case), "responses": responses,
               "event_count": len(events), "prompt": prompt, "timed_out": timed_out}
    prefix.with_suffix(".summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({"case": str(case), "turn": turn, "exit_code": returncode, "responses": responses,
                      "changed_code": before != summary["after_code"]}, ensure_ascii=False))
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", type=Path)
    parser.add_argument("--init", action="store_true")
    parser.add_argument("--flags", default="{}", help="JSON fixture fault flags; no credentials")
    parser.add_argument("--prompt-file", type=Path)
    parser.add_argument("--run-codex", action="store_true", help="Explicitly authorize one real Codex turn using current ChatGPT login")
    parser.add_argument("--timeout", type=int, default=300, help="Maximum seconds for one real turn")
    args = parser.parse_args()
    if args.init:
        print(make_case(args.case, json.loads(args.flags)))
    if args.run_codex:
        if args.prompt_file is None:
            parser.error("--prompt-file is required for a real turn")
        if args.timeout < 1:
            parser.error("--timeout must be positive")
        run_turn(args.case, args.prompt_file.read_text(encoding="utf-8"), args.timeout)


if __name__ == "__main__":
    main()
