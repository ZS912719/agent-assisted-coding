"""Execute documented gh/Git examples offline; this does not evaluate agent decisions."""

import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
import tempfile

import pytest


ROOT = Path(__file__).resolve().parents[1]
REFERENCE = ROOT / "skills/github-agent-collab/references/commands.md"
GH_FIXTURE = ROOT / "tests/fixtures/skill_gh.py"


@pytest.fixture
def walkthrough(request):
    # Keep Git objects below Windows path limits without changing system settings.
    temporary_root = ROOT / ".local"
    temporary_root.mkdir(exist_ok=True)
    workspace = tempfile.TemporaryDirectory(prefix="skill-", dir=temporary_root)
    request.addfinalizer(workspace.cleanup)
    tmp_path = Path(workspace.name)
    checkout = tmp_path / "source checkout"
    checkout.mkdir()
    remote = tmp_path / "remote.git"

    def git(*args):
        result = subprocess.run(["git", *args], cwd=checkout, capture_output=True, text=True, timeout=20)
        assert result.returncode == 0, result.stderr
        return result.stdout.strip()

    git("init", "--bare", str(remote))
    git("init", "--initial-branch=main")
    (checkout / "AGENTS.md").write_text("Fixture repository instructions\n", encoding="utf-8")
    (checkout / "context.md").write_text("Reviewed pinned decision\n", encoding="utf-8")
    git("add", ".")
    git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.com", "commit", "-m", "test: fixture base")
    commit = git("rev-parse", "HEAD")
    git("remote", "add", "origin", str(remote))
    git("push", "origin", "main")
    (checkout / "context.md").write_text("Unreviewed working-tree change\n", encoding="utf-8")
    comment = checkout / "completion evidence.md"
    comment.write_text(f"Status: in_review\nSource commit: {commit}\nValidation: fixture self-check passed; no live checks.\n", encoding="utf-8")
    pr_body = checkout / "pr body.md"
    pr_body.write_text(f"Implements fixture task at {commit}; real permissions untested.\n", encoding="utf-8")
    state_path = tmp_path / "gh-state.json"
    state_path.write_text(json.dumps({
        "calls": [], "published_comments": [], "created_prs": [],
        "issue": {"number": 7, "title": "Fixture task", "body": "Confirmed scope", "state": "OPEN", "assignees": [], "labels": [], "url": "https://github.com/fixture/project/issues/7", "updatedAt": "2026-12-10T00:00:00Z"},
        "comments": [{"id": number, "body": "Prior discussion"} for number in range(1, 101)] + [{"id": 101, "body": "Later requirement needs explicit confirmation"}],
        "pr": {"number": 8, "headRefOid": commit, "isDraft": True},
    }), encoding="utf-8")
    variables = {"REPOSITORY": "fixture/project", "ISSUE_NUMBER": "7", "BASE_BRANCH": "main", "SOURCE_COMMIT": commit, "KNOWLEDGE_COMMIT": commit, "CONTEXT_PATH": "context.md", "COMMENT_FILE": str(comment), "PR_BODY_FILE": str(pr_body), "BRANCH_NAME": "codex/fixture"}
    blocks = re.findall(r"```sh\n(.*?)\n```", REFERENCE.read_text(encoding="utf-8"), re.S)

    def execute(block, **extra_env):
        environment = dict(os.environ, SKILL_GH_STATE=str(state_path), **extra_env)
        # A shell-local gh function redirects every request to the offline fixture.
        # All Git commands, interpolation and body-file paths execute in a real shell.
        if os.name == "nt":
            shell = shutil.which("pwsh")
            assert shell, "PowerShell 7 is needed for the Windows command walkthrough"
            def literal(value):
                return "'" + value.replace("'", "''") + "'"
            assignments = "\n".join(f"${key} = {literal(value)}" for key, value in variables.items())
            shim = f"function gh {{ & {literal(sys.executable)} -I {literal(str(GH_FIXTURE))} @args; if ($LASTEXITCODE -ne 0) {{ throw 'gh fixture failed' }} }}"
            script = "$ErrorActionPreference = 'Stop'\n$PSNativeCommandUseErrorActionPreference = $true\n" + assignments + "\n" + shim + "\n" + block
            command = [shell, "-NoProfile", "-NonInteractive", "-Command", script]
        else:
            assignments = "\n".join(f"{key}={shlex.quote(value)}" for key, value in variables.items())
            shim = f'gh() {{ {shlex.quote(sys.executable)} -I {shlex.quote(str(GH_FIXTURE))} "$@"; }}'
            command = ["sh", "-eu", "-c", assignments + "\n" + shim + "\n" + block]
        return subprocess.run(command, cwd=checkout, env=environment, capture_output=True, text=True, encoding="utf-8", timeout=60)

    return execute, blocks, state_path, variables


def test_documented_preflight_and_delivery_use_pinned_context_and_all_comments(walkthrough):
    execute, blocks, state_path, variables = walkthrough
    output = []
    for block in blocks:
        result = execute(block)
        assert result.returncode == 0, result.stderr
        output.append(result.stdout)
    combined = "\n".join(output)
    assert "Later requirement needs explicit confirmation" in combined
    assert "Reviewed pinned decision" in combined
    assert "Unreviewed working-tree change" not in combined
    state = json.loads(state_path.read_text(encoding="utf-8"))
    assert len(state["published_comments"]) == 1
    assert variables["SOURCE_COMMIT"] in state["published_comments"][0]
    assert state["created_prs"] == [{"body": Path(variables["PR_BODY_FILE"]).read_text(encoding="utf-8"), "draft": True}]


def test_documented_reads_surface_failure_instead_of_empty_success(walkthrough):
    execute, blocks, state_path, _ = walkthrough
    result = execute(blocks[0], SKILL_FAIL_READ="1")
    assert result.returncode != 0
    assert "Fixture remote read unavailable" in result.stderr
    state = json.loads(state_path.read_text(encoding="utf-8"))
    assert not state["published_comments"] and not state["created_prs"]


def test_accepted_write_timeout_can_be_read_back_without_reposting(walkthrough):
    execute, blocks, state_path, variables = walkthrough
    # Follow the documented stop/read-back branch rather than replaying publication.
    publication = blocks[-1].splitlines()[0]
    result = execute(publication, SKILL_WRITE_TIMEOUT="1")
    assert result.returncode != 0
    comments_read = next(line for line in blocks[0].splitlines() if "/comments?" in line)
    read_back = execute(comments_read)
    assert read_back.returncode == 0, read_back.stderr
    assert variables["SOURCE_COMMIT"] in read_back.stdout
    state = json.loads(state_path.read_text(encoding="utf-8"))
    assert len(state["published_comments"]) == 1
    assert not state["created_prs"]
