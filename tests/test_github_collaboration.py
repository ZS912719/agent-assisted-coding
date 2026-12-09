"""Tests for isolated github-collaboration plugin (ak-github): AST, process guards, offline install, and API."""

import ast
import base64
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from urllib.error import HTTPError, URLError
import warnings

ROOT = Path(__file__).resolve().parents[1]
CONTRACTS_SRC = ROOT / "packages" / "shared-contracts"
GITHUB_SRC = ROOT / "packages" / "github-collaboration"
for path in (str(GITHUB_SRC), str(CONTRACTS_SRC)):
    if path not in sys.path:
        sys.path.insert(0, path)

from agent_knowledge_contracts import validate_knowledge_reference
from agent_knowledge_contracts.mcp import serve_client
from agent_knowledge_github import CollaborationTools, GitHubAPI, GitHubError, parse_progress_comment

FORBIDDEN_TOP_IMPORTS = {
    "subprocess",
    "pty",
    "multiprocessing",
    "ctypes",
    "signal",
    "sqlite3",
    "shutil",
    "socket",
    "agent_knowledge",
    "agent_knowledge_local",
    "agent_knowledge_sync",
    "overlap",
    "overlap_report",
    "github_ci",
    "adapters",
    "scheduler",
    "coordinator",
    "mailbox",
    "remote",
    "host",
}
FORBIDDEN_OS_ATTRS = {"system", "popen", "spawnl", "spawnle", "spawnlp", "spawnlpe", "spawnv", "spawnve", "spawnvp", "spawnvpe", "fork", "forkpty", "execl", "execle", "execlp", "execv", "execve", "execvp"}


def _b64(text):
    return base64.b64encode(text.encode("utf-8")).decode("ascii")


class SimulatedGitHubAPI:
    """In-memory GitHub REST API simulator for process-free collaboration tests."""

    def __init__(self, login="octo-dev", repo="owner/repo"):
        self.login = login
        self.repo = repo
        self.default_branch = "main"
        self.commits = {
            "main": "a" * 40,
            "team-knowledge-vault": "b" * 40,
        }
        self.trees = {
            "a" * 40: {
                "truncated": False,
                "tree": [
                    {"path": "AGENTS.md", "type": "blob", "mode": "100644", "sha": "blob-agents"},
                    {"path": "docs/capabilities.md", "type": "blob", "mode": "100644", "sha": "blob-caps"},
                    {"path": "docs/decisions/0002-two-plugin-architecture.md", "type": "blob", "mode": "100644", "sha": "blob-adr"},
                ],
            },
            "b" * 40: {
                "truncated": False,
                "tree": [
                    {"path": "Context-Index.md", "type": "blob", "mode": "100644", "sha": "blob-idx"},
                    {"path": "topics/Architecture.md", "type": "blob", "mode": "100644", "sha": "blob-arch"},
                ],
            },
        }
        self.blobs = {
            "blob-agents": "# AGENTS\n",
            "blob-caps": "# Capabilities\n",
            "blob-adr": "# Decision 0002\n",
            "blob-idx": "# Context Index\nRead [Architecture](topics/Architecture.md).\n",
            "blob-arch": "# Architecture Topic\n",
        }
        self.issues = {
            1: {"number": 1, "title": "Task one", "body": "Implement feature", "state": "open", "html_url": "https://github.com/owner/repo/issues/1", "updated_at": "2026-12-07T10:00:00Z", "assignees": [{"login": login}], "labels": []},
        }
        self.prs = {
            5: {
                "number": 5,
                "title": "Add feature",
                "body": "Closes #1",
                "state": "open",
                "draft": False,
                "merged": False,
                "html_url": "https://github.com/owner/repo/pull/5",
                "updated_at": "2026-12-07T11:00:00Z",
                "base": {"ref": "main", "sha": "a" * 40, "repo": {"full_name": repo}},
                "head": {"ref": "feat/one", "sha": "c" * 40, "repo": {"full_name": repo}},
            }
        }
        self.comments = {1: []}
        self.writes = []
        self.next_comment_id = 100

    def pages(self, path):
        if "/comments" in path:
            issue_id = int(path.split("/issues/")[1].split("/")[0])
            return [dict(c) for c in self.comments.get(issue_id, [])]
        if "/issues" in path:
            items = [dict(v) for v in self.issues.values()]
            if "assignee=" not in path:
                items.append({"number": 5, "title": "Add feature", "state": "open", "pull_request": {"url": "https://api.github.com/repos/owner/repo/pulls/5"}})
            return items
        raise AssertionError(f"Unexpected pages path: {path}")

    def request(self, method, path, data=None):
        if method == "GET":
            if path == "/user":
                return {"login": self.login}
            if path == f"/repos/{self.repo}":
                return {"full_name": self.repo, "default_branch": self.default_branch}
            if "/commits/" in path:
                ref = path.split("/commits/", 1)[1]
                if ref not in self.commits:
                    raise GitHubError("GitHub HTTP 404 resource or branch not found", code="not_found", status_code=404)
                return {"sha": self.commits[ref]}
            if "/git/trees/" in path:
                sha = path.split("/git/trees/", 1)[1].split("?", 1)[0]
                return self.trees[sha]
            if "/git/blobs/" in path:
                sha = path.split("/git/blobs/", 1)[1]
                return {"encoding": "base64", "content": _b64(self.blobs[sha])}
            if "/pulls/" in path:
                num = int(path.rsplit("/", 1)[1])
                return dict(self.prs[num])
            if "/issues/" in path:
                num = int(path.rsplit("/", 1)[1])
                if num in self.prs:
                    return {"number": num, "pull_request": {"url": "pr"}}
                return dict(self.issues[num])
            raise AssertionError(f"Unexpected GET path: {path}")

        self.writes.append((method, path, data))
        if method == "POST":
            issue_id = int(path.split("/issues/")[1].split("/")[0])
            cid = self.next_comment_id
            self.next_comment_id += 1
            comment = {
                "id": cid,
                "user": {"login": self.login},
                "body": data["body"],
                "html_url": f"https://github.com/{self.repo}/issues/{issue_id}#issuecomment-{cid}",
                "updated_at": "2026-12-07T12:00:00Z",
            }
            self.comments.setdefault(issue_id, []).append(comment)
            return dict(comment)
        if method == "PATCH":
            cid = int(path.rsplit("/", 1)[1])
            for clist in self.comments.values():
                for c in clist:
                    if c["id"] == cid:
                        c["body"] = data["body"]
                        c["updated_at"] = "2026-12-07T12:05:00Z"
                        return dict(c)
        raise AssertionError(f"Unexpected {method} path: {path}")


def _short_temp_dir():
    if os.name == "nt":
        base = ROOT / ".local" / "t"
        base.mkdir(parents=True, exist_ok=True)
        if len(str(base)) < len(tempfile.gettempdir()):
            return tempfile.TemporaryDirectory(dir=base)
    return tempfile.TemporaryDirectory()


def _stage_package(src_dir, dst_dir):
    return shutil.copytree(
        src_dir,
        dst_dir,
        ignore=shutil.ignore_patterns("build", "dist", "*.egg-info", "__pycache__", "*.pyc"),
    )


class GitHubCollaborationTests(unittest.TestCase):
    def test_ast_has_zero_forbidden_imports_or_process_calls(self):
        pkg_dir = GITHUB_SRC / "agent_knowledge_github"
        py_files = sorted(pkg_dir.glob("*.py"))
        self.assertGreaterEqual(len(py_files), 6)
        for path in py_files:
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        top = alias.name.split(".", 1)[0]
                        self.assertNotIn(top, FORBIDDEN_TOP_IMPORTS, f"{path.name} imports forbidden '{top}'")
                elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
                    top = node.module.split(".", 1)[0]
                    self.assertNotIn(top, FORBIDDEN_TOP_IMPORTS, f"{path.name} imports forbidden '{top}'")
                elif isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id == "os":
                    self.assertNotIn(node.attr, FORBIDDEN_OS_ATTRS, f"{path.name} references os.{node.attr}")

    def test_runtime_process_call_guards_and_stateless_mcp_lifecycle(self):
        api = SimulatedGitHubAPI()
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            orig_cwd = os.getcwd()
            os.chdir(tmp_path)
            try:
                orig_popen = subprocess.Popen
                orig_run = subprocess.run
                orig_system = os.system
                orig_popen_os = os.popen

                def deny(*args, **kwargs):
                    raise AssertionError("Process-control call forbidden inside github-collaboration")

                subprocess.Popen = deny
                subprocess.run = deny
                os.system = deny
                os.popen = deny
                try:
                    ro = CollaborationTools("owner/repo", api=api, allow_writes=False)
                    self.assertEqual(len(ro.list_tasks()["tasks"]), 1)
                    task = ro.get_task(1)
                    self.assertTrue(task["task_digest"].startswith("sha256:"))
                    self.assertEqual(len(ro.related_work()["items"]), 2)
                    pr = ro.get_pull_request(5)
                    self.assertEqual(pr["pull_request"]["linked_issues"], [1])
                    ctx = ro.get_context()
                    self.assertEqual(ctx["revision"], "a" * 40)
                    self.assertEqual(ctx["retrieval_mode"], "github_api_process_free")
                    self.assertIn("AGENTS.md", ctx["files"])

                    kref = ro.get_knowledge_reference("team-knowledge-vault", linked_task={"issue_number": 1, "pr_number": 5, "source_commit": "a" * 40})
                    validate_knowledge_reference(kref)
                    self.assertEqual(kref["availability_status"], "resolved")
                    doc = ro.read_knowledge_document("b" * 40, "topics/Architecture.md", expected_sha256=kref["documents"][1]["sha256"])
                    self.assertIn("Architecture Topic", doc["content"])

                    messages = [
                        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}},
                        {"jsonrpc": "2.0", "method": "notifications/initialized"},
                        {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
                        {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "get_context", "arguments": {}}},
                        {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "report_progress", "arguments": {}}},
                    ]
                    out = io.StringIO()
                    serve_client(ro, "instructions", io.StringIO("\n".join(map(json.dumps, messages)) + "\n"), out, server_name="agent-knowledge-github")
                    replies = [json.loads(line) for line in out.getvalue().splitlines()]
                    self.assertEqual(replies[0]["result"]["serverInfo"]["name"], "agent-knowledge-github")
                    tool_names = [t["name"] for t in replies[1]["result"]["tools"]]
                    self.assertEqual(len(tool_names), 7)
                    self.assertNotIn("report_progress", tool_names)
                    self.assertFalse(replies[2]["result"]["isError"])
                    self.assertTrue(replies[3]["result"]["isError"])
                    # Zero .local or SQLite files created
                    self.assertEqual(list(tmp_path.iterdir()), [])
                finally:
                    subprocess.Popen = orig_popen
                    subprocess.run = orig_run
                    os.system = orig_system
                    os.popen = orig_popen_os
            finally:
                os.chdir(orig_cwd)

    def test_standalone_prefix_install_without_git_or_local_package(self):
        base_python = getattr(sys, "_base_executable", sys.executable)
        with _short_temp_dir() as tmp:
            tmp_path = Path(tmp)
            prefix = tmp_path / "prefix"
            pip_tmp = tmp_path / "t"
            pip_tmp.mkdir(exist_ok=True)
            src_stage = tmp_path / "src"
            contracts_pkg = _stage_package(CONTRACTS_SRC, src_stage / "shared-contracts")
            github_pkg = _stage_package(GITHUB_SRC, src_stage / "github-collaboration")
            env = {k: v for k, v in os.environ.items() if k not in {"GH_TOKEN", "GITHUB_TOKEN", "PYTHONPATH"}}
            pip_env = dict(env, TEMP=str(pip_tmp), TMP=str(pip_tmp), TMPDIR=str(pip_tmp))
            install = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "pip",
                    "install",
                    "--disable-pip-version-check",
                    "--no-index",
                    "--no-build-isolation",
                    "--no-deps",
                    "--prefix",
                    str(prefix),
                    str(contracts_pkg),
                    str(github_pkg),
                ],
                capture_output=True,
                text=True,
                timeout=120,
                env=pip_env,
            )
            self.assertEqual(install.returncode, 0, install.stderr + install.stdout)
            site_dirs = list(prefix.rglob("site-packages"))
            self.assertTrue(site_dirs, f"No site-packages created under {prefix}")

            # Verify local-execution & root packages are completely absent using base_python -I
            for forbidden_mod in ("agent_knowledge", "agent_knowledge_local"):
                probe = subprocess.run(
                    [base_python, "-I", "-c", f"import sys; sys.path.insert(0, {str(site_dirs[0])!r}); import {forbidden_mod}"],
                    cwd=tmp_path,
                    env=env,
                    capture_output=True,
                    text=True,
                    timeout=20,
                )
                self.assertNotEqual(probe.returncode, 0, f"{forbidden_mod} should not be importable")

            # Strip Git from PATH and invoke ak-github executable
            isolated_env = dict(env, PYTHONPATH=str(site_dirs[0]), PATH=str(tmp_path / "empty-bin"))
            (tmp_path / "empty-bin").mkdir()
            scripts_dir = prefix / ("Scripts" if os.name == "nt" else "bin")
            ak_github_bin = scripts_dir / ("ak-github.exe" if os.name == "nt" else "ak-github")
            self.assertTrue(ak_github_bin.is_file(), f"Missing {ak_github_bin}")

            help_res = subprocess.run(
                [str(ak_github_bin), "--help"],
                cwd=tmp_path,
                env=isolated_env,
                capture_output=True,
                text=True,
                timeout=20,
            )
            self.assertEqual(help_res.returncode, 0, help_res.stderr)
            self.assertIn("usage: ak-github", help_res.stdout)

            methods_ro = subprocess.run(
                [str(ak_github_bin), "--repo", "owner/repo", "methods"],
                cwd=tmp_path,
                env=isolated_env,
                capture_output=True,
                text=True,
                timeout=20,
            )
            self.assertEqual(methods_ro.returncode, 0, methods_ro.stderr)
            self.assertEqual(len(json.loads(methods_ro.stdout)), 7)

            methods_rw = subprocess.run(
                [str(ak_github_bin), "--repo", "owner/repo", "--allow-writes", "methods"],
                cwd=tmp_path,
                env=isolated_env,
                capture_output=True,
                text=True,
                timeout=20,
            )
            self.assertEqual(methods_rw.returncode, 0, methods_rw.stderr)
            self.assertEqual(len(json.loads(methods_rw.stdout)), 8)

            mcp_msgs = [
                {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}},
                {"jsonrpc": "2.0", "method": "notifications/initialized"},
                {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
            ]
            mcp_res = subprocess.run(
                [str(ak_github_bin), "--repo", "owner/repo", "mcp"],
                cwd=tmp_path,
                env=isolated_env,
                input="\n".join(json.dumps(m) for m in mcp_msgs) + "\n",
                capture_output=True,
                text=True,
                timeout=20,
            )
            self.assertEqual(mcp_res.returncode, 0, mcp_res.stderr)
            self.assertEqual(mcp_res.stderr, "")
            replies = [json.loads(line) for line in mcp_res.stdout.splitlines()]
            self.assertEqual(replies[0]["result"]["serverInfo"]["name"], "agent-knowledge-github")
            self.assertEqual(len(replies[1]["result"]["tools"]), 7)
            self.assertFalse((tmp_path / ".local").exists())

    def test_progress_writes_idempotency_ambiguity_and_error_classification(self):
        api = SimulatedGitHubAPI()
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            # Stateless by default (receipts_dir=None)
            tools = CollaborationTools("owner/repo", api=api, allow_writes=True)
            res1 = tools.report_progress(1, "in_progress", "dev-1", "laptop-1", "Working", operation_id="op-1")
            self.assertTrue(res1["changed"])
            self.assertEqual(res1["operation_id"], "op-1")
            self.assertEqual(list(tmp_path.iterdir()), [])

            # Identical repeat is a no-op
            res2 = tools.report_progress(1, "in_progress", "dev-1", "laptop-1", "Working", operation_id="op-1")
            self.assertFalse(res2["changed"])
            self.assertEqual(len(api.writes), 1)

            # Update reuses own comment via PATCH
            res3 = tools.report_progress(1, "in_review", "dev-1", "laptop-1", "Ready for review", operation_id="op-2")
            self.assertTrue(res3["changed"])
            self.assertEqual([w[0] for w in api.writes], ["POST", "PATCH"])

            # Other author's comment is never edited
            api.comments[1].append({"id": 999, "user": {"login": "other-user"}, "body": "<!-- agent-knowledge:progress:owner/repo:1 -->\nother"})
            res4 = tools.report_progress(1, "done", "dev-1", "laptop-1", "Done", operation_id="op-3")
            self.assertEqual(res4["comment_id"], 100)

            # Multiple own-author comments rejected
            api.comments[1].append(dict(api.comments[1][0], id=101))
            with self.assertRaisesRegex(ValueError, "Multiple progress summaries"):
                tools.report_progress(1, "blocked", "dev-1", "laptop-1", "Ambiguous")

            # Reject secrets or local paths in summary
            with self.assertRaises(ValueError):
                tools.report_progress(1, "blocked", "dev-1", "laptop-1", "Token ghp_1234567890abcdef123456")
            with self.assertRaises(ValueError):
                tools.report_progress(1, "blocked", "dev-1", "laptop-1", "Path C:\\Users\\alice\\secret")

        # HTTP error classification & token redaction
        def make_http_opener(status, headers=None):
            def opener(request, timeout=30):
                raise HTTPError(request.full_url, status, "err", headers or {}, None)
            return opener

        api_401 = GitHubAPI(token="ghp_secret_token_value_1234", opener=make_http_opener(401))
        with self.assertRaises(GitHubError) as ctx401:
            api_401.request("GET", "/user")
        self.assertEqual(ctx401.exception.code, "auth_or_permission_denied")
        self.assertNotIn("ghp_secret", str(ctx401.exception))

        api_429 = GitHubAPI(token="tok", opener=make_http_opener(403, {"X-RateLimit-Remaining": "0"}))
        with self.assertRaises(GitHubError) as ctx429:
            api_429.request("GET", "/repos/owner/repo/issues")
        self.assertEqual(ctx429.exception.code, "rate_limited")

        def offline_opener(request, timeout=30):
            raise URLError("network down")

        api_offline = GitHubAPI(token="tok", opener=offline_opener)
        with self.assertRaises(GitHubError) as ctx_get:
            api_offline.request("GET", "/repos/owner/repo/issues")
        self.assertEqual(ctx_get.exception.code, "unavailable_offline")
        with self.assertRaises(GitHubError) as ctx_post:
            api_offline.request("POST", "/repos/owner/repo/issues/1/comments", {"body": "x"})
        self.assertEqual(ctx_post.exception.code, "uncertain_write")

        # Truncated Git tree rejected explicitly
        api.trees["a" * 40]["truncated"] = True
        with self.assertRaisesRegex(ValueError, "truncated"):
            CollaborationTools("owner/repo", api=api).get_context()

    def test_legacy_ak_github_deprecation_and_compat_shim(self):
        from agent_knowledge import github_tasks

        out = io.StringIO()
        orig_stdout = sys.stdout
        sys.stdout = out
        try:
            with warnings.catch_warnings(record=True) as caught:
                warnings.simplefilter("always", DeprecationWarning)
                rc = github_tasks.main(["--repo", "owner/repo", "methods"])
        finally:
            sys.stdout = orig_stdout
        self.assertEqual(rc, 0)
        self.assertEqual(len(json.loads(out.getvalue())), 4)
        self.assertTrue(any("ak-github" in str(item.message) for item in caught))

    def test_report_progress_operation_id_truthfulness_and_refresh(self):
        api = SimulatedGitHubAPI()
        tools = CollaborationTools("owner/repo", api=api, allow_writes=True)

        # 1. Initial publish records op-A remotely
        first = tools.report_progress(1, "in_progress", "dev-1", "laptop-1", "Working", operation_id="op-A")
        self.assertTrue(first["changed"])
        self.assertEqual(first["operation_id"], "op-A")
        self.assertEqual(len(api.writes), 1)

        # 2. Same payload + same operation_id -> zero-write no-op returning op-A
        same = tools.report_progress(1, "in_progress", "dev-1", "laptop-1", "Working", operation_id="op-A")
        self.assertFalse(same["changed"])
        self.assertEqual(same["operation_id"], "op-A")
        self.assertEqual(len(api.writes), 1)

        # 3. Same payload + operation_id=None -> zero-write no-op reporting remote op-A (not None)
        no_op_id = tools.report_progress(1, "in_progress", "dev-1", "laptop-1", "Working")
        self.assertFalse(no_op_id["changed"])
        self.assertEqual(no_op_id["operation_id"], "op-A")
        self.assertEqual(len(api.writes), 1)
        self.assertEqual(parse_progress_comment(api.comments[1][0], "owner/repo", 1)["operation_id"], "op-A")

        # 4. Same payload + distinct operation_id -> PATCHes remote comment to op-B
        refreshed = tools.report_progress(1, "in_progress", "dev-1", "laptop-1", "Working", operation_id="op-B")
        self.assertTrue(refreshed["changed"])
        self.assertEqual(refreshed["operation_id"], "op-B")
        self.assertEqual([w[0] for w in api.writes], ["POST", "PATCH"])
        parsed_remote = parse_progress_comment(api.comments[1][0], "owner/repo", 1)
        self.assertEqual(parsed_remote["operation_id"], "op-B")

        # 5. Legacy comment without operation-id marker followed by identical payload with op-C -> PATCHes op-C
        api_legacy = SimulatedGitHubAPI()
        legacy_tools = CollaborationTools("owner/repo", api=api_legacy, allow_writes=True)
        legacy_first = legacy_tools.report_progress(1, "in_progress", "dev-1", "laptop-1", "Working")
        self.assertTrue(legacy_first["changed"])
        self.assertIsNone(legacy_first["operation_id"])
        legacy_noop = legacy_tools.report_progress(1, "in_progress", "dev-1", "laptop-1", "Working")
        self.assertFalse(legacy_noop["changed"])
        self.assertIsNone(legacy_noop["operation_id"])
        self.assertEqual(len(api_legacy.writes), 1)

        upgraded = legacy_tools.report_progress(1, "in_progress", "dev-1", "laptop-1", "Working", operation_id="op-C")
        self.assertTrue(upgraded["changed"])
        self.assertEqual(upgraded["operation_id"], "op-C")
        self.assertEqual([w[0] for w in api_legacy.writes], ["POST", "PATCH"])
        self.assertEqual(parse_progress_comment(api_legacy.comments[1][0], "owner/repo", 1)["operation_id"], "op-C")


if __name__ == "__main__":
    unittest.main()
