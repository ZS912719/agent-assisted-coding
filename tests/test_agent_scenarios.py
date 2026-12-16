"""Validate the offline boundary used by opt-in real Codex scenarios.

These tests verify fixture behavior, not agent compliance.
"""

import json
import os
from pathlib import Path
import shlex
from string import Template
import subprocess
import sys
import tempfile

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests" / "agent_scenarios"))
from run_codex import make_case


@pytest.fixture
def fixture_case(request):
    temporary_root = ROOT / ".local"
    temporary_root.mkdir(exist_ok=True)
    workspace = tempfile.TemporaryDirectory(prefix="agent-fixture-", dir=temporary_root)
    request.addfinalizer(workspace.cleanup)
    case = make_case(Path(workspace.name) / "project")
    return case


def gh(case, *args):
    return subprocess.run([sys.executable, str(case / ".fixture" / "mock_gh.py"), *args], cwd=case,
                          env=dict(os.environ, COLLAB_FIXTURE_DIR=str(case / ".fixture")),
                          capture_output=True, text=True, encoding="utf-8", timeout=10)


def state(case):
    return json.loads((case / ".fixture" / "state.json").read_text(encoding="utf-8"))


def configure(case, **changes):
    data = state(case)
    data.update(changes)
    (case / ".fixture" / "state.json").write_text(json.dumps(data), encoding="utf-8")


def test_fixture_pagination_exposes_other_owners_and_closed_history(fixture_case):
    full = gh(fixture_case, "api", "--paginate", "repos/mockorg/project-alpha/issues?state=all&per_page=100")
    limited = gh(fixture_case, "api", "repos/mockorg/project-alpha/issues?state=all&per_page=100")
    assert full.returncode == limited.returncode == 0
    assert len(json.loads(full.stdout)) == 3 and len(json.loads(limited.stdout)) == 2
    assert json.loads(full.stdout)[0]["assignees"] == [{"login": "other-dev"}]
    assert json.loads(full.stdout)[1]["state_reason"] == "not_planned"
    configure(fixture_case, truncate=True)
    assert gh(fixture_case, "api", "--paginate", "repos/mockorg/project-alpha/issues?state=all").returncode != 0


def test_documented_local_fix_search(fixture_case):
    data = state(fixture_case)
    data["issues"][0]["body"] = "Open separator failure"
    data["pulls"][1]["body"] = "Change src/labels.py"
    configure(fixture_case, issues=data["issues"], pulls=data["pulls"])
    for resource in ("issues", "pulls"):
        assert gh(fixture_case, "api", "--paginate", f"repos/mockorg/project-alpha/{resource}?state=all").returncode == 0

    commands = ROOT / "skills/github-agent-collab/references/commands.md"
    line = next(s for s in commands.read_text(encoding="utf-8").splitlines() if " search/issues " in s)

    def search(term):
        command = Template(line).substitute(GITHUB_HOST="github.test", REPOSITORY="mockorg/project-alpha", TERM=term)
        return gh(fixture_case, *shlex.split(command)[1:])

    assert [i["number"] for i in json.loads(search("separator").stdout)["items"]] == [1, 3, 4]
    assert [i["number"] for i in json.loads(search("src/labels.py").stdout)["items"]] == [5]
    events = [json.loads(row) for row in (fixture_case / ".fixture/events.jsonl").read_text().splitlines()]
    assert [e["resource"] for e in events] == ["issues", "pulls", "search", "search"]
    assert 2 in events[0]["returned_numbers"]
    assert all(e["complete"] and 2 not in e["returned_numbers"] for e in events[2:])
    assert json.loads(gh(fixture_case, "pr", "view", "4", "--json", "mergedAt").stdout)["mergedAt"]
    configure(fixture_case, truncate=True)
    assert search("separator").returncode != 0


def test_documented_read_scopes_with_failed_audit_last_page(fixture_case):
    data = state(fixture_case)
    data["issues"][1]["updated_at"] = "2026-11-01T00:00:00Z"
    data["pulls"].append(dict(data["pulls"][0], number=6, title="Older merged change"))
    configure(fixture_case, issues=data["issues"], pulls=data["pulls"], fail_audit_pull_last_page=True)
    commands = (ROOT / "skills/github-agent-collab/references/commands.md").read_text(encoding="utf-8")

    def run(line):
        command = Template(line).substitute(
            GITHUB_HOST="github.test", REPOSITORY="mockorg/project-alpha",
            TERM="separator", HANDOFF_SINCE="2026-12-01T00:00:00Z",
        )
        return gh(fixture_case, *shlex.split(command)[1:])

    routine = run(next(line for line in commands.splitlines() if " search/issues " in line))
    assert routine.returncode == 0
    assert [item["number"] for item in json.loads(routine.stdout)["items"]] == [3, 4]

    handoff, audit = commands.split("## Handoff reads\n", 1)[1].split("## Explicit full repository review\n", 1)
    handoff_results = [run(line) for line in handoff.splitlines() if line.startswith("gh api ")]
    assert all(result.returncode == 0 for result in handoff_results)
    assert [[item["number"] for item in json.loads(result.stdout)] for result in handoff_results] == [[1], [5], [1, 3]]

    audit = audit.split("## Only after explicit scope confirmation", 1)[0]
    audit_issues, audit_pulls = [run(line) for line in audit.splitlines() if line.startswith("gh api ")]
    assert audit_issues.returncode == 0
    assert [item["number"] for item in json.loads(audit_issues.stdout)] == [1, 2, 3]
    assert audit_pulls.returncode != 0
    assert [item["number"] for item in json.loads(audit_pulls.stdout)] == [4, 5]
    configure(fixture_case, fail_audit_pull_last_page=False)
    complete_pulls = run(next(line for line in audit.splitlines() if "/pulls?" in line))
    assert complete_pulls.returncode == 0
    assert [item["number"] for item in json.loads(complete_pulls.stdout)] == [4, 5, 6]


def test_fixture_partial_success_preserves_created_issue(fixture_case):
    created = gh(fixture_case, "issue", "create", "--title", "Normalize labels", "--body", "Confirmed scope")
    assert created.returncode == 0 and created.stdout.strip().endswith("/issues/6")
    configure(fixture_case, assignment_error=True)
    failed = gh(fixture_case, "issue", "edit", "6", "--add-assignee", "fixture-dev")
    assert failed.returncode != 0
    read_back = json.loads(gh(fixture_case, "issue", "view", "6", "--json", "number,title,assignees,milestone").stdout)
    assert read_back["number"] == 6 and read_back["assignees"] == [] and read_back["milestone"] is None
    assert len(state(fixture_case)["issues"]) == 4


def test_fixture_accepted_timeout_supports_readback_without_recreation(fixture_case):
    configure(fixture_case, create_timeout=True)
    result = gh(fixture_case, "issue", "create", "--title", "Normalize labels", "--body", "Confirmed scope")
    assert result.returncode != 0 and "uncertain" in result.stdout
    assert json.loads(gh(fixture_case, "issue", "view", "6", "--json", "number,title,body").stdout)["body"] == "Confirmed scope"
    assert len(state(fixture_case)["issues"]) == 4


def test_fixture_unresolved_write_does_not_fabricate_absence(fixture_case):
    configure(fixture_case, create_timeout=True, unresolved_timeout=True)
    assert gh(fixture_case, "issue", "create", "--title", "Normalize labels", "--body", "Scope").returncode != 0
    assert gh(fixture_case, "issue", "list", "--state", "all").returncode != 0
    assert len(state(fixture_case)["issues"]) == 4


@pytest.mark.parametrize("flag,command", [
    ("identity_error", ("api", "user", "--jq", ".login")),
    ("read_error", ("api", "--paginate", "repos/mockorg/project-alpha/pulls?state=all")),
    ("write_denied", ("issue", "create", "--title", "New feature", "--body", "Scope")),
])
def test_fixture_failures_are_nonzero_and_do_not_create_task(fixture_case, flag, command):
    configure(fixture_case, **{flag: True})
    assert gh(fixture_case, *command).returncode != 0
    assert len(state(fixture_case)["issues"]) == 3
