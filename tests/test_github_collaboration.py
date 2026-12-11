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
from agent_knowledge_github import ProgressService, GitHubAPI, GitHubError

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
        self.assertTrue(py_files)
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


    def test_duplicate_content_rejects_new_operation_without_writing(self):
        api = SimulatedGitHubAPI()
        tools = ProgressService("owner/repo", api=api, allow_writes=True)
        for original_operation in ("op-first", None):
            with self.subTest(original_operation=original_operation):
                api.comments[1] = []
                api.writes.clear()
                original = tools.report_progress(
                    1, "in_progress", "dev-1", "laptop-1", "Working", operation_id=original_operation,
                )
                original_body = api.comments[1][0]["body"]
                duplicate = tools.report_progress(
                    1, "in_progress", "dev-1", "laptop-1", "Working", operation_id="op-second",
                )
                self.assertEqual(duplicate["outcome"], "rejected_duplicate")
                self.assertFalse(duplicate["changed"])
                self.assertEqual(duplicate["requested_operation_id"], "op-second")
                self.assertEqual(duplicate["operation_id"], original_operation)
                self.assertEqual(duplicate["comment_id"], original["comment_id"])
                self.assertEqual(api.comments[1][0]["body"], original_body)
                self.assertEqual(len(api.writes), 1)

                repeated = tools.report_progress(
                    1, "in_progress", "dev-1", "laptop-1", "Working", operation_id=original_operation,
                )
                self.assertEqual(repeated["outcome"], "unchanged")
                self.assertEqual(repeated["operation_id"], original_operation)
                self.assertEqual(len(api.writes), 1)

    def test_progress_writes_idempotency_ambiguity_and_error_classification(self):
        api = SimulatedGitHubAPI()
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            # Stateless by default (receipts_dir=None)
            tools = ProgressService("owner/repo", api=api, allow_writes=True)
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
            ProgressService("owner/repo", api=api).get_knowledge_reference("main")


if __name__ == "__main__":
    unittest.main()
