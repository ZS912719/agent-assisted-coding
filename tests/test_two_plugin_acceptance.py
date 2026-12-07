"""End-to-end two-plugin isolation, outage reconciliation, and simulated two-device acceptance suite (#14)."""

import base64
from concurrent.futures import ThreadPoolExecutor
import copy
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest

ROOT = Path(__file__).resolve().parents[1]
CONTRACTS_SRC = ROOT / "packages" / "shared-contracts"
LOCAL_SRC = ROOT / "packages" / "local-execution"
GITHUB_SRC = ROOT / "packages" / "github-collaboration"
SYNC_SRC = ROOT / "packages" / "sync-coordinator"
for p in (str(SYNC_SRC), str(GITHUB_SRC), str(LOCAL_SRC), str(CONTRACTS_SRC)):
    if p not in sys.path:
        sys.path.insert(0, p)

from agent_knowledge_contracts import (
    Conflict,
    validate_execution_receipt,
    validate_knowledge_reference,
    validate_synchronization_receipt,
)
from agent_knowledge_github import CollaborationTools, GitHubError, compute_task_digest, progress_payload_digest
from agent_knowledge_local.executor import LocalExecutor
from agent_knowledge_local.receipts import ReceiptStore
from agent_knowledge_local.reconcile import ReconcileService
from agent_knowledge_local.scheduler import Scheduler
from agent_knowledge_local.service import Identity, Service
from agent_knowledge_local.store import RecordStore
from agent_knowledge_sync import SyncCoordinator, SyncQueueStore


def _b64(text):
    return base64.b64encode(text.encode("utf-8")).decode("ascii")


class AcceptanceGitHubSimulator:
    """In-memory GitHub simulator supporting Issues, PRs, knowledge branch, and injected outages."""

    def __init__(self, repo="owner/repo", branch="team-knowledge-vault"):
        self.repo = repo
        self.branch = branch
        self.login = "device-a-owner"
        self.default_branch = "main"
        self.source_commit = "a" * 40
        self.knowledge_commit = "b" * 40
        self.issue = {
            "number": 14,
            "title": "Two-plugin acceptance flow",
            "body": "Author change in src/feature.py and share pinned knowledge.",
            "state": "open",
            "html_url": "https://github.com/owner/repo/issues/14",
            "updated_at": "2026-12-07T18:00:00Z",
            "assignees": [{"login": self.login}],
            "labels": [],
        }
        self.pr = {
            "number": 42,
            "title": "feat: add feature.py",
            "body": "Implements #14",
            "state": "open",
            "draft": False,
            "merged": False,
            "html_url": "https://github.com/owner/repo/pull/42",
            "updated_at": "2026-12-07T18:30:00Z",
            "base": {"ref": "main", "sha": self.source_commit, "repo": {"full_name": repo}},
            "head": {"ref": "feat/14", "sha": "c" * 40, "repo": {"full_name": repo}},
        }
        self.files = {
            self.knowledge_commit: {
                "Context-Index.md": "# Context Index\n- [Acceptance](topics/Acceptance.md)\n",
                "topics/Acceptance.md": "# Acceptance Topic\nVerified two-plugin split.\n",
            }
        }
        self.comments = []
        self.writes = []
        self.mode = "online"  # online | offline | timeout_after_write
        self.next_id = 700

    def task_digest(self):
        return compute_task_digest(self.issue)

    def pages(self, path):
        if "/comments" in path:
            return [dict(c) for c in self.comments]
        if "/issues" in path:
            return [dict(self.issue), {"number": 42, "pull_request": {"url": "pr"}}]
        raise AssertionError(f"Unexpected pages path: {path}")

    def request(self, method, path, data=None):
        if self.mode == "offline":
            if method == "GET":
                raise GitHubError("GitHub request failed; remote service unavailable", code="unavailable_offline")
            raise GitHubError("GitHub request failed; write outcome uncertain", code="uncertain_write")
        if method == "GET":
            if path == "/user":
                return {"login": self.login}
            if path == f"/repos/{self.repo}":
                return {"full_name": self.repo, "default_branch": self.default_branch}
            if path.endswith(f"/commits/{self.branch}"):
                return {"sha": self.knowledge_commit}
            if "/git/trees/" in path:
                commit = path.split("/git/trees/", 1)[1].split("?", 1)[0]
                return {
                    "truncated": False,
                    "tree": [
                        {"path": rel, "type": "blob", "mode": "100644", "sha": f"{commit}:{rel}"}
                        for rel in sorted(self.files[commit])
                    ],
                }
            if "/git/blobs/" in path:
                blob_id = path.split("/git/blobs/", 1)[1]
                commit, rel = blob_id.split(":", 1)
                return {"encoding": "base64", "content": _b64(self.files[commit][rel])}
            if "/pulls/42" in path:
                return dict(self.pr)
            if "/issues/14" in path:
                return dict(self.issue)
            raise AssertionError(f"Unexpected GET: {path}")

        self.writes.append((method, path, data))
        if method == "POST":
            cid = self.next_id
            self.next_id += 1
            comment = {
                "id": cid,
                "user": {"login": self.login},
                "body": data["body"],
                "html_url": f"https://github.com/{self.repo}/issues/14#issuecomment-{cid}",
                "updated_at": "2026-12-07T18:35:00Z",
            }
            self.comments.append(comment)
            if self.mode == "timeout_after_write":
                raise GitHubError("Timeout after write; write outcome uncertain", code="uncertain_write")
            return dict(comment)
        if method == "PATCH":
            cid = int(path.rsplit("/", 1)[1])
            for c in self.comments:
                if c["id"] == cid:
                    c["body"] = data["body"]
                    c["updated_at"] = "2026-12-07T18:40:00Z"
                    if self.mode == "timeout_after_write":
                        raise GitHubError("Timeout after patch; write outcome uncertain", code="uncertain_write")
                    return dict(c)
        raise AssertionError(f"Unexpected {method}: {path}")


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


class TwoPluginAcceptanceTests(unittest.TestCase):
    def _pip_install(self, prefix, *package_dirs, env):
        pip_tmp = Path(prefix).parent / "t"
        pip_tmp.mkdir(parents=True, exist_ok=True)
        stage_root = Path(prefix).parent / "s" / Path(prefix).name
        staged_dirs = [
            _stage_package(Path(d), stage_root / Path(d).name)
            for d in package_dirs
        ]
        pip_env = dict(env, TEMP=str(pip_tmp), TMP=str(pip_tmp), TMPDIR=str(pip_tmp))
        res = subprocess.run(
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
                *(str(d) for d in staged_dirs),
            ],
            capture_output=True,
            text=True,
            timeout=120,
            env=pip_env,
        )
        self.assertEqual(res.returncode, 0, res.stderr + res.stdout)
        site_dirs = list(prefix.rglob("site-packages"))
        self.assertTrue(site_dirs)
        return site_dirs[0], prefix / ("Scripts" if os.name == "nt" else "bin")

    def test_independent_and_full_prefix_installations(self):
        base_python = getattr(sys, "_base_executable", sys.executable)
        env = {k: v for k, v in os.environ.items() if k not in {"GH_TOKEN", "GITHUB_TOKEN", "PYTHONPATH"}}
        with _short_temp_dir() as tmp:
            tmp_path = Path(tmp)

            # 1. Local-only install
            local_site, local_scripts = self._pip_install(tmp_path / "p_local", CONTRACTS_SRC, LOCAL_SRC, env=env)
            for forbidden in ("agent_knowledge", "agent_knowledge_github", "agent_knowledge_sync"):
                probe = subprocess.run(
                    [base_python, "-I", "-c", f"import sys; sys.path.insert(0, {str(local_site)!r}); import {forbidden}"],
                    cwd=tmp_path, env=env, capture_output=True, text=True, timeout=20,
                )
                self.assertNotEqual(probe.returncode, 0, f"Local-only must not include {forbidden}")
            ak_local = local_scripts / ("ak-local.exe" if os.name == "nt" else "ak-local")
            self.assertEqual(subprocess.run([str(ak_local), "--help"], env=dict(env, PYTHONPATH=str(local_site)), capture_output=True, timeout=20).returncode, 0)

            # 2. Collaboration-only install (no Git in PATH, zero .local created)
            gh_site, gh_scripts = self._pip_install(tmp_path / "p_gh", CONTRACTS_SRC, GITHUB_SRC, env=env)
            for forbidden in ("agent_knowledge", "agent_knowledge_local", "agent_knowledge_sync"):
                probe = subprocess.run(
                    [base_python, "-I", "-c", f"import sys; sys.path.insert(0, {str(gh_site)!r}); import {forbidden}"],
                    cwd=tmp_path, env=env, capture_output=True, text=True, timeout=20,
                )
                self.assertNotEqual(probe.returncode, 0, f"Collaboration-only must not include {forbidden}")
            empty_bin = tmp_path / "empty-bin"
            empty_bin.mkdir()
            ak_gh = gh_scripts / ("ak-github.exe" if os.name == "nt" else "ak-github")
            gh_work = tmp_path / "gh-work"
            gh_work.mkdir()
            gh_methods = subprocess.run(
                [str(ak_gh), "--repo", "owner/repo", "methods"],
                cwd=gh_work,
                env=dict(env, PYTHONPATH=str(gh_site), PATH=str(empty_bin)),
                capture_output=True,
                text=True,
                timeout=20,
            )
            self.assertEqual(gh_methods.returncode, 0, gh_methods.stderr)
            self.assertEqual(len(json.loads(gh_methods.stdout)), 7)
            self.assertFalse((gh_work / ".local").exists())

            # 3. Full + Sync install
            full_site, full_scripts = self._pip_install(
                tmp_path / "p_full", CONTRACTS_SRC, LOCAL_SRC, GITHUB_SRC, SYNC_SRC, env=env
            )
            ak_sync = full_scripts / ("ak-sync.exe" if os.name == "nt" else "ak-sync")
            sync_help = subprocess.run(
                [str(ak_sync), "--help"],
                cwd=tmp_path,
                env=dict(env, PYTHONPATH=str(full_site)),
                capture_output=True,
                text=True,
                timeout=20,
            )
            self.assertEqual(sync_help.returncode, 0, sync_help.stderr)
            self.assertIn("usage: ak-sync", sync_help.stdout)

    def test_end_to_end_local_execution_outage_reconciliation_and_two_device_sharing(self):
        sim = AcceptanceGitHubSimulator()
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            # --- Device A workspace & local-execution setup ---
            ws_a = tmp_path / "device-a-workspace"
            (ws_a / "src").mkdir(parents=True)
            (ws_a / "src" / "feature.py").write_text("VALUE = 1\n", encoding="utf-8")
            subprocess.run(["git", "-C", str(ws_a), "init"], check=True, capture_output=True)
            subprocess.run(["git", "-C", str(ws_a), "config", "user.name", "Device A"], check=True)
            subprocess.run(["git", "-C", str(ws_a), "config", "user.email", "device-a@example.com"], check=True)
            subprocess.run(["git", "-C", str(ws_a), "add", "src/feature.py"], check=True)
            subprocess.run(["git", "-C", str(ws_a), "commit", "-m", "init"], check=True, capture_output=True)
            real_base_commit = subprocess.run(
                ["git", "-C", str(ws_a), "rev-parse", "HEAD"], check=True, capture_output=True, text=True
            ).stdout.strip()
            sim.source_commit = real_base_commit
            sim.pr["base"]["sha"] = real_base_commit

            state_a = tmp_path / "device-a.sqlite"
            store_a = RecordStore(str(state_a))
            service_a = Service(store_a, Identity.local(operator=True))
            service_a.create_space(
                "acceptance-space",
                str(tmp_path / "knowledge.git"),
                "team",
                "proj",
                {service_a.identity.name: ["read", "write"]},
            )
            scheduler_a = Scheduler.create(
                tmp_path / "mailbox-run",
                {
                    "state": str(state_a),
                    "space_id": "acceptance-space",
                    "source": str(ws_a),
                    "task": "Two-plugin acceptance mailbox check",
                    "author": {"kind": "codex", "command": ["codex"], "cwd": str(ws_a)},
                    "reviewer": {"kind": "claude", "command": ["claude"], "cwd": str(ws_a)},
                },
            )
            self.assertEqual(scheduler_a.step(dry_run=True)["status"], "ready")
            self.assertEqual(len(service_a.list_mailbox_runs("acceptance-space")), 1)

            handoff_dir = tmp_path / "handoff"
            executor = LocalExecutor(store_a, handoff_dir=handoff_dir)

            request_ok = {
                "contract_type": "execution-request",
                "contract_version": "1.0",
                "request_id": "req-acc-14",
                "task_ref": {
                    "repository": "owner/repo",
                    "issue_number": 14,
                    "issue_updated_at": "2026-12-07T18:00:00Z",
                    "task_digest": sim.task_digest(),
                },
                "accountable_github_user": "device-a-owner",
                "executor": {"worker_id": "local-author-1", "device_id": "device-a"},
                "workspace_boundary": {
                    "workspace_scope": "repo-branch:feat/14",
                    "base_commit": sim.source_commit,
                    "allowed_paths": ["src/"],
                    "write_mode": "scoped_write",
                },
                "permission_boundary": {
                    "role": "author",
                    "client_kind": "codex",
                    "approval_mode": "explicit_operator_grant",
                    "network_required_for_local_run": False,
                },
                "knowledge_ref": None,
                "authorized_at": "2026-12-07T18:05:00Z",
            }
            stub_writer = {
                "kind": "codex",
                "command": [
                    sys.executable,
                    "-c",
                    "from pathlib import Path; Path('src/feature.py').write_text('VALUE = 2\\n', encoding='utf-8')",
                ],
                "args": [],
                "environment": {},
            }

            # Inject GitHub outage BEFORE authorized local execution runs
            sim.mode = "offline"
            exec_receipt = executor.execute(request_ok, stub_writer, ws_a, "Update VALUE=2", timeout=20)
            validate_execution_receipt(exec_receipt)
            self.assertEqual(exec_receipt["status"], "completed")
            self.assertEqual((ws_a / "src" / "feature.py").read_text(encoding="utf-8"), "VALUE = 2\n")

            # Sync-coordinator ingests receipt while offline -> local execution stays completed
            sync_store = SyncQueueStore(tmp_path / "sync-a")
            tools_a = CollaborationTools("owner/repo", api=sim, allow_writes=True)
            coord = SyncCoordinator(sync_store, tools_a)
            sync_id = coord.ingest_handoff_dir(handoff_dir, expected_candidate_ref="pr:42@" + "c" * 40)["ingested"][0]

            out_offline = coord.sync_once()
            self.assertEqual(out_offline["unavailable_offline"], [sync_id])
            self.assertEqual(exec_receipt["status"], "completed")

            # Reconnect with write timeout (accepted remotely, client saw timeout -> reconciling)
            sim.mode = "timeout_after_write"
            rec = sync_store.get_record(sync_id)
            rec["next_retry_at"] = None
            sync_store.put_record(rec)
            out_timeout = coord.sync_once()
            self.assertEqual(out_timeout["reconciling"], [sync_id])
            self.assertEqual(len(sim.writes), 1)

            # Reconnect cleanly -> automatic GET confirms remote effect with 0 duplicate writes
            sim.mode = "online"
            out_confirmed = coord.sync_once()
            self.assertEqual(out_confirmed["confirmed_remote"], [sync_id])
            self.assertEqual(len(sim.writes), 1)

            # --- Uncertain execution is parked for human and never replayed ---
            request_uncertain = dict(request_ok, request_id="req-acc-uncertain")
            request_uncertain["task_ref"] = dict(request_ok["task_ref"], issue_number=15)
            stub_timeout = {
                "kind": "codex",
                "command": [sys.executable, "-c", "import time; time.sleep(5)"],
                "args": [],
                "environment": {},
            }
            uncertain_receipt = executor.execute(request_uncertain, stub_timeout, ws_a, "Slow task", timeout=0.3)
            self.assertEqual(uncertain_receipt["status"], "uncertain_execution")
            self.assertTrue(uncertain_receipt["requires_human_reconciliation"])
            self.assertFalse(uncertain_receipt["replay_permitted"])
            with self.assertRaisesRegex(Exception, "automatic replay is forbidden"):
                executor.execute(request_uncertain, stub_writer, ws_a, "Retry blocked", timeout=10)
            reconcile = ReconcileService(store_a)
            reconcile.resolve(uncertain_receipt["receipt_id"], "confirmed_failed", "Inspected timeout", "device-a-owner")

            # --- Device B (collaboration-only, zero local Git/SQLite, process-guarded) ---
            orig_popen = subprocess.Popen
            orig_run = subprocess.run

            def deny(*args, **kwargs):
                raise AssertionError("Device B collaboration plugin must not invoke local processes")

            subprocess.Popen = deny
            subprocess.run = deny
            try:
                tools_b = CollaborationTools("owner/repo", api=sim, allow_writes=False)
                b_task = tools_b.get_task(14)
                b_pr = tools_b.get_pull_request(42)
                b_kref = tools_b.get_knowledge_reference(
                    "team-knowledge-vault",
                    linked_task={"issue_number": 14, "pr_number": 42, "source_commit": sim.source_commit},
                )
                validate_knowledge_reference(b_kref)
                self.assertEqual(b_task["task_digest"], sim.task_digest())
                self.assertEqual(b_pr["pull_request"]["head"]["sha"], "c" * 40)
                self.assertEqual(b_kref["knowledge_commit"], sim.knowledge_commit)
                topic_entry = next(d for d in b_kref["documents"] if d["path"] == "topics/Acceptance.md")
                b_doc = tools_b.read_knowledge_document(
                    b_kref["knowledge_commit"], topic_entry["path"], expected_sha256=topic_entry["sha256"]
                )
                self.assertIn("Verified two-plugin split.", b_doc["content"])
                self.assertTrue(any("op-" in c["body"] for c in b_task["comments"]))
            finally:
                subprocess.Popen = orig_popen
                subprocess.run = orig_run

    def test_review_regressions_interrupted_attempt_repo_mismatch_stale_overwrite_and_broken_index(self):
        sim = AcceptanceGitHubSimulator()
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            ws = tmp_path / "ws"
            (ws / "src").mkdir(parents=True)
            store = RecordStore(str(tmp_path / "local.sqlite"))

            # 1. Interrupted LocalExecutor attempt surfaces for human reconciliation and blocks replay
            launches = []

            def interrupt_runner(argv, cwd, stdin_text, timeout, stopped, on_started=None, env=None):
                launches.append("interrupted")
                if on_started is not None:
                    on_started(4242)
                raise KeyboardInterrupt("Simulated crash")

            req = {
                "contract_type": "execution-request",
                "contract_version": "1.0",
                "request_id": "req-acc-interrupt",
                "task_ref": {
                    "repository": "owner/repo",
                    "issue_number": 14,
                    "issue_updated_at": "2026-12-07T18:00:00Z",
                    "task_digest": sim.task_digest(),
                },
                "accountable_github_user": "device-a-owner",
                "executor": {"worker_id": "local-author-1", "device_id": "device-a"},
                "workspace_boundary": {
                    "workspace_scope": "repo-branch:feat/14",
                    "base_commit": sim.source_commit,
                    "allowed_paths": ["src/"],
                    "write_mode": "scoped_write",
                },
                "permission_boundary": {
                    "role": "author",
                    "client_kind": "codex",
                    "approval_mode": "explicit_operator_grant",
                    "network_required_for_local_run": False,
                },
                "knowledge_ref": None,
                "authorized_at": "2026-12-07T18:05:00Z",
            }
            stub = {"kind": "codex", "command": [sys.executable, "-c", "print('ok')"], "args": [], "environment": {}}
            with self.assertRaises(KeyboardInterrupt):
                LocalExecutor(store, runner=interrupt_runner).execute(req, stub, ws, "run")
            self.assertEqual(len(ReconcileService(store).list_pending()["execution_receipts"]), 1)
            with self.assertRaisesRegex(Exception, "automatic replay is forbidden"):
                LocalExecutor(store, runner=lambda *a, **k: launches.append("replay")).execute(req, stub, ws, "retry")
            self.assertEqual(launches, ["interrupted"])

            # 2. SyncCoordinator rejects wrong target repository & refuses overwriting newer external remote progress
            sync_store = SyncQueueStore(tmp_path / "sync")
            wrong_coord = SyncCoordinator(sync_store, CollaborationTools("wrong/repo", api=sim, allow_writes=True))
            q_wrong = wrong_coord.enqueue_progress_intent(
                "req-wrong", "owner/repo", 14, sim.task_digest(), "in_progress", "w1", "d1", "wrong repo"
            )
            self.assertEqual(wrong_coord.sync_once()["human_action_required"], [q_wrong["sync_id"]])
            self.assertEqual(len(sim.writes), 0)

            right_tools = CollaborationTools("owner/repo", api=sim, allow_writes=True)
            right_coord = SyncCoordinator(SyncQueueStore(tmp_path / "sync2"), right_tools)
            q_stale = right_coord.enqueue_progress_intent(
                "req-stale", "owner/repo", 14, sim.task_digest(), "in_progress", "w1", "d1", "stale"
            )
            right_tools.report_progress(14, "done", "w1", "d1", "Newer done", operation_id="op-ext-done")
            self.assertEqual(right_coord.sync_once()["human_action_required"], [q_stale["sync_id"]])
            self.assertEqual(len(sim.writes), 1)

            # 3. Dangling Context-Index reference is surfaced explicitly as stale_reference
            del sim.files[sim.knowledge_commit]["topics/Acceptance.md"]
            kref = right_tools.get_knowledge_reference("team-knowledge-vault")
            validate_knowledge_reference(kref)
            self.assertEqual(kref["availability_status"], "stale_reference")
            self.assertEqual(kref["diagnostic_code"], "missing_indexed_document")

    def test_re_review_regressions_live_child_preservation_and_same_second_sync_order(self):
        sim = AcceptanceGitHubSimulator()
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            ws1 = tmp_path / "ws1"
            ws2 = tmp_path / "ws2"
            (ws1 / "src").mkdir(parents=True)
            (ws2 / "src").mkdir(parents=True)
            handoff = tmp_path / "handoff"
            store = RecordStore(str(tmp_path / "local.sqlite"))

            # 1. Live subprocess attempt survives list_pending, export_handoff, and another task startup.
            req_live = {
                "contract_type": "execution-request",
                "contract_version": "1.0",
                "request_id": "req-acc-live-1",
                "task_ref": {
                    "repository": "owner/repo",
                    "issue_number": 14,
                    "issue_updated_at": "2026-12-07T18:00:00Z",
                    "task_digest": sim.task_digest(),
                },
                "accountable_github_user": "device-a-owner",
                "executor": {"worker_id": "local-author-1", "device_id": "device-a"},
                "workspace_boundary": {
                    "workspace_scope": "repo-branch:feat/14",
                    "base_commit": sim.source_commit,
                    "allowed_paths": ["src/"],
                    "write_mode": "scoped_write",
                },
                "permission_boundary": {
                    "role": "author",
                    "client_kind": "codex",
                    "approval_mode": "explicit_operator_grant",
                    "network_required_for_local_run": False,
                },
                "knowledge_ref": None,
                "authorized_at": "2026-12-07T18:05:00Z",
            }
            req_other = dict(req_live, request_id="req-acc-other-2")
            req_other["task_ref"] = dict(req_live["task_ref"], issue_number=16)
            req_other["workspace_boundary"] = dict(req_live["workspace_boundary"], write_mode="read_only", allowed_paths=[])

            observed = {}

            def live_runner(argv, cwd, stdin_text, timeout, stopped, on_started=None, env=None):
                child = subprocess.Popen(
                    [
                        sys.executable,
                        "-c",
                        "import pathlib, time; time.sleep(0.15); pathlib.Path('src/out.py').write_text('ok=1\\n', encoding='utf-8')",
                    ],
                    cwd=cwd,
                )
                try:
                    if on_started is not None:
                        on_started(child.pid)
                    observed["pending"] = ReconcileService(store).list_pending()["execution_receipts"]
                    observed["export"] = ReceiptStore(store).export_handoff(tmp_path / "live-export")
                    other_stub = {"kind": "codex", "command": [sys.executable, "-c", "print('ok')"], "args": [], "environment": {}}
                    observed["other_status"] = LocalExecutor(store).execute(req_other, other_stub, ws2, "other")["status"]
                    rc = child.wait(timeout=15)
                finally:
                    if child.poll() is None:
                        child.kill()
                        child.wait(timeout=5)
                return {"stdout": "", "stderr": "", "exit_code": rc, "reason": None}

            stub = {"kind": "codex", "command": [sys.executable, "-c", "print('ok')"], "args": [], "environment": {}}
            completed = LocalExecutor(store, handoff_dir=handoff, runner=live_runner).execute(req_live, stub, ws1, "live")
            self.assertEqual(observed["pending"], [])
            self.assertEqual(observed["export"]["count"], 0)
            self.assertEqual(observed["other_status"], "completed")
            self.assertEqual(completed["status"], "completed")

            # 2. Same-second in_progress intent cannot overwrite completion even under reverse alphabetical sync_ids.
            ReceiptStore(store).export_handoff(handoff)
            same_ts = datetime(2026, 12, 7, 21, 0, 0, tzinfo=timezone.utc)
            same_iso = "2026-12-07T21:00:00Z"
            sync_store = SyncQueueStore(tmp_path / "sync-order")
            tools = CollaborationTools("owner/repo", api=sim, allow_writes=True)
            coord = SyncCoordinator(sync_store, tools)

            stale_digest = progress_payload_digest("in_progress", "local-author-1", "device-a", "Working", [])
            done_digest = progress_payload_digest("in_review", "local-author-1", "device-a", completed["summary"], [])
            sync_store.put_record(
                {
                    "receipt": validate_synchronization_receipt(
                        {
                            "contract_type": "synchronization-receipt",
                            "contract_version": "1.0",
                            "sync_id": "sync-z-old-intent",
                            "source_kind": "progress_intent",
                            "execution_receipt_id": None,
                            "request_id": "req-acc-live-1",
                            "operation_id": "op-z-old",
                            "intended_target": {
                                "repository": "owner/repo",
                                "target_kind": "issue_comment",
                                "target_number": 14,
                                "expected_task_digest": sim.task_digest(),
                                "expected_candidate_ref": None,
                            },
                            "intended_state": "in_progress",
                            "payload_digest": f"sha256:{stale_digest}",
                            "sync_status": "pending_sync",
                            "remote_evidence": None,
                            "requires_human_action": False,
                            "last_checked_at": same_iso,
                        }
                    ),
                    "payload": {
                        "issue": 14,
                        "status": "in_progress",
                        "worker": "local-author-1",
                        "device": "device-a",
                        "summary": "Working",
                        "artifacts": [],
                    },
                    "linked_execution_status": None,
                    "blocked_reason": None,
                    "attempt_count": 0,
                    "max_attempts": 10,
                    "next_retry_at": None,
                    "superseded_by": None,
                    "note": None,
                    "human_resolutions": [],
                    "created_at": same_iso,
                }
            )
            sync_store.put_record(
                {
                    "receipt": validate_synchronization_receipt(
                        {
                            "contract_type": "synchronization-receipt",
                            "contract_version": "1.0",
                            "sync_id": "sync-a-new-done",
                            "source_kind": "execution_receipt",
                            "execution_receipt_id": completed["receipt_id"],
                            "request_id": "req-acc-live-1",
                            "operation_id": "op-a-done",
                            "intended_target": {
                                "repository": "owner/repo",
                                "target_kind": "issue_comment",
                                "target_number": 14,
                                "expected_task_digest": sim.task_digest(),
                                "expected_candidate_ref": None,
                            },
                            "intended_state": "in_review",
                            "payload_digest": f"sha256:{done_digest}",
                            "sync_status": "confirmed_remote",
                            "remote_evidence": {
                                "observed_comment_id": 700,
                                "observed_updated_at": same_iso,
                                "matched_fields": ["operation_id", "payload_digest", "target_number"],
                            },
                            "requires_human_action": False,
                            "last_checked_at": same_iso,
                        }
                    ),
                    "payload": {
                        "issue": 14,
                        "status": "in_review",
                        "worker": "local-author-1",
                        "device": "device-a",
                        "summary": completed["summary"],
                        "artifacts": [],
                    },
                    "linked_execution_status": "completed",
                    "blocked_reason": None,
                    "attempt_count": 0,
                    "max_attempts": 10,
                    "next_retry_at": None,
                    "superseded_by": None,
                    "note": None,
                    "human_resolutions": [],
                    "created_at": same_iso,
                }
            )
            tools.report_progress(14, "in_review", "local-author-1", "device-a", completed["summary"], operation_id="op-a-done")
            out = coord.sync_once(now=same_ts)
            self.assertEqual(out["human_action_required"], ["sync-z-old-intent"])
            self.assertEqual(len(sim.writes), 1)
            self.assertIn("in_review", sim.comments[0]["body"])

            # 3. Simultaneous LocalExecutor.execute() calls for one request serialize cleanly (1 launch, 1 Conflict).
            barrier = threading.Barrier(2, timeout=10)
            launch_lock = threading.Lock()
            launches = 0
            orig_active = ReceiptStore.active_attempts_for

            def barrier_active(self_store, request_id, repository, issue_number):
                res = orig_active(self_store, request_id, repository, issue_number)
                if request_id == "req-acc-race":
                    barrier.wait()
                return res

            def race_runner(argv, cwd, stdin_text, timeout, stopped, on_started=None, env=None):
                nonlocal launches
                with launch_lock:
                    launches += 1
                if on_started is not None:
                    on_started(os.getpid())
                return {"stdout": "ok", "stderr": "", "exit_code": 0, "reason": None}

            req_race = dict(req_live, request_id="req-acc-race")
            req_race["task_ref"] = dict(req_live["task_ref"], issue_number=17)
            req_race["workspace_boundary"] = dict(req_live["workspace_boundary"], write_mode="read_only", allowed_paths=[])
            ws3 = tmp_path / "ws3"
            (ws3 / "src").mkdir(parents=True)
            ReceiptStore.active_attempts_for = barrier_active
            try:
                def run_race():
                    return LocalExecutor(store, runner=race_runner).execute(copy.deepcopy(req_race), stub, ws3, "race")

                with ThreadPoolExecutor(max_workers=2) as pool:
                    futures = [pool.submit(run_race) for _ in range(2)]
                    race_results = []
                    race_conflicts = []
                    for fut in futures:
                        try:
                            race_results.append(fut.result())
                        except Conflict as exc:
                            race_conflicts.append(str(exc))
                self.assertEqual(launches, 1)
                self.assertEqual([r["status"] for r in race_results], ["completed"])
                self.assertEqual(len(race_conflicts), 1)
            finally:
                ReceiptStore.active_attempts_for = orig_active


if __name__ == "__main__":
    unittest.main()
