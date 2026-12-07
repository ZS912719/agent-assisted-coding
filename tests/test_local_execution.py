"""Tests for isolated local-execution plugin, scoped writes, outage survival, and human reconciliation."""

import ast
import copy
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import warnings

ROOT = Path(__file__).resolve().parents[1]
CONTRACTS_SRC = ROOT / "packages" / "shared-contracts"
LOCAL_SRC = ROOT / "packages" / "local-execution"
for path in (str(LOCAL_SRC), str(CONTRACTS_SRC)):
    if path not in sys.path:
        sys.path.insert(0, path)

from agent_knowledge_contracts import CLIENT_KINDS, Conflict, Denied, KnowledgeError, validate_execution_receipt
from agent_knowledge_local.adapters import invocation, reject_session_switches
from agent_knowledge_local.cli import main as ak_local_main
from agent_knowledge_local.executor import LocalExecutor
from agent_knowledge_local.legacy import inspect_legacy_state, migrate_legacy_state
from agent_knowledge_local.receipts import ReceiptStore
from agent_knowledge_local.reconcile import ReconcileService
from agent_knowledge_local.scheduler import Scheduler
from agent_knowledge_local.service import Identity, Service
from agent_knowledge_local.settings import SettingsController, SettingsWindow
from agent_knowledge_local.store import RecordStore

FORBIDDEN_LOCAL_IMPORTS = {
    "agent_knowledge",
    "github_tasks",
    "overlap",
    "overlap_report",
    "github_ci",
}


def make_request(
    request_id="req-20261206-01",
    write_mode="scoped_write",
    allowed_paths=None,
    base_commit=None,
    client_kind="codex",
    issue_number=10,
):
    return {
        "contract_type": "execution-request",
        "contract_version": "1.0",
        "request_id": request_id,
        "task_ref": {
            "repository": "ZS912719/agent-knowledge-management",
            "issue_number": issue_number,
            "issue_updated_at": "2026-12-06T12:00:00Z",
            "task_digest": "sha256:" + "a" * 64,
        },
        "accountable_github_user": "ZS912719",
        "executor": {"worker_id": "local-author-1", "device_id": "workstation-primary"},
        "workspace_boundary": {
            "workspace_scope": "repo-branch:feat/local-execution-plugin",
            "base_commit": base_commit or ("0" * 40),
            "allowed_paths": ["src/"] if allowed_paths is None else allowed_paths,
            "write_mode": write_mode,
        },
        "permission_boundary": {
            "role": "author",
            "client_kind": client_kind,
            "approval_mode": "explicit_operator_grant",
            "network_required_for_local_run": False,
        },
        "knowledge_ref": None,
        "authorized_at": "2026-12-06T12:01:00Z",
    }


def make_stub_client(kind="codex", script_code="print('ok')"):
    return {
        "kind": kind,
        "command": [sys.executable, "-c", script_code],
        "args": [],
        "environment": {},
    }


def _short_temp_dir():
    if os.name == "nt" and len(tempfile.gettempdir()) > 55:
        base = ROOT / ".local" / "t"
        base.mkdir(parents=True, exist_ok=True)
        return tempfile.TemporaryDirectory(dir=base)
    return tempfile.TemporaryDirectory()


class LocalExecutionTests(unittest.TestCase):
    def test_local_execution_ast_has_zero_collaboration_or_root_imports(self):
        package_dir = LOCAL_SRC / "agent_knowledge_local"
        py_files = sorted(package_dir.glob("*.py"))
        self.assertGreater(len(py_files), 15)
        for path in py_files:
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        top = alias.name.split(".", 1)[0]
                        self.assertNotIn(top, FORBIDDEN_LOCAL_IMPORTS, f"{path.name} imports forbidden '{top}'")
                elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
                    top = node.module.split(".", 1)[0]
                    self.assertNotIn(top, FORBIDDEN_LOCAL_IMPORTS, f"{path.name} imports forbidden '{top}'")

    def test_standalone_prefix_install_activates_local_plugin_without_github_package(self):
        base_python = getattr(sys, "_base_executable", sys.executable)
        with _short_temp_dir() as tmp:
            tmp_path = Path(tmp)
            prefix = tmp_path / "prefix"
            env = {k: v for k, v in os.environ.items() if k not in {"GH_TOKEN", "GITHUB_TOKEN", "PYTHONPATH"}}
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
                    str(CONTRACTS_SRC),
                    str(LOCAL_SRC),
                ],
                capture_output=True,
                text=True,
                timeout=120,
                env=env,
            )
            self.assertEqual(install.returncode, 0, install.stderr + install.stdout)
            site_dirs = list(prefix.rglob("site-packages"))
            self.assertTrue(site_dirs, f"No site-packages created under {prefix}")
            isolated_env = dict(env, PYTHONPATH=str(site_dirs[0]))

            # Verify collaboration root package is absent in the isolated installation.
            probe = subprocess.run(
                [base_python, "-I", "-c", f"import sys; sys.path.insert(0, {str(site_dirs[0])!r}); import agent_knowledge"],
                cwd=tmp_path,
                env=env,
                capture_output=True,
                text=True,
                timeout=20,
            )
            self.assertNotEqual(probe.returncode, 0)

            scripts_dir = prefix / ("Scripts" if os.name == "nt" else "bin")
            ak_local_bin = scripts_dir / ("ak-local.exe" if os.name == "nt" else "ak-local")
            self.assertTrue(ak_local_bin.is_file(), f"Missing {ak_local_bin}")

            help_res = subprocess.run(
                [str(ak_local_bin), "--help"],
                cwd=tmp_path,
                env=isolated_env,
                capture_output=True,
                text=True,
                timeout=20,
            )
            self.assertEqual(help_res.returncode, 0, help_res.stderr)
            self.assertIn("usage: ak-local", help_res.stdout)
            self.assertNotIn("github", help_res.stdout.lower().split("execute")[0])
            self.assertFalse((tmp_path / ".local").exists())

            messages = [
                {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}},
                {"jsonrpc": "2.0", "method": "notifications/initialized"},
                {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
            ]
            mcp_res = subprocess.run(
                [str(ak_local_bin), "--state", str(tmp_path / "local.sqlite"), "mcp"],
                cwd=tmp_path,
                env=isolated_env,
                input="\n".join(json.dumps(m) for m in messages) + "\n",
                capture_output=True,
                text=True,
                timeout=20,
            )
            self.assertEqual(mcp_res.returncode, 0, mcp_res.stderr)
            self.assertEqual(mcp_res.stderr, "")
            replies = [json.loads(line) for line in mcp_res.stdout.splitlines()]
            self.assertEqual(replies[0]["result"]["serverInfo"]["name"], "agent-knowledge-local")
            tool_names = {t["name"] for t in replies[1]["result"]["tools"]}
            self.assertEqual(len(tool_names), 30)
            self.assertIn("list_execution_receipts", tool_names)
            self.assertIn("get_execution_receipt", tool_names)
            self.assertNotIn("list_tasks", tool_names)
            self.assertNotIn("report_progress", tool_names)

    def test_all_five_clients_support_modes_and_reject_permission_bypass(self):
        self.assertEqual(CLIENT_KINDS, frozenset({"deepseek", "antigravity", "codex", "claude", "opencode"}))
        for kind in sorted(CLIENT_KINDS):
            client = {"kind": kind, "command": [kind], "args": []}
            ro_argv, _ = invocation(client, "prompt", write_mode="read_only")
            sw_argv, _ = invocation(client, "prompt", write_mode="scoped_write")
            self.assertTrue(ro_argv and sw_argv)
            if kind == "codex":
                self.assertIn("read-only", ro_argv)
                self.assertIn("workspace-write", sw_argv)
            elif kind == "claude":
                self.assertIn("dontAsk", ro_argv)
                self.assertIn("acceptEdits", sw_argv)
            elif kind == "deepseek":
                self.assertIn("never", ro_argv)
                self.assertIn("on-request", sw_argv)

            bad_flag = "--model=--bad" if kind == "opencode" else "--dangerously-skip-permissions"
            with self.assertRaises(KnowledgeError):
                reject_session_switches({"kind": kind, "command": [kind], "args": [bad_flag]})

    def test_scoped_write_authorized_and_out_of_bounds_stub_subprocess(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ws = root / "workspace"
            (ws / "src").mkdir(parents=True)
            (ws / "docs").mkdir(parents=True)
            (ws / "src" / "main.py").write_text("x = 1\n", encoding="utf-8")
            (ws / "docs" / "keep.md").write_text("unchanged\n", encoding="utf-8")
            handoff = root / "handoff"
            store = RecordStore(root / "local.sqlite")
            executor = LocalExecutor(store, handoff_dir=handoff)

            # 1. Authorized scoped_write inside src/ succeeds offline (no GH_TOKEN).
            script_ok = (
                "import pathlib, sys; "
                "pathlib.Path('src/main.py').write_text('x = 2\\n', encoding='utf-8'); "
                "print('{\"status\": \"ok\"}')"
            )
            client = {"kind": "antigravity", "command": [sys.executable, "-c", script_ok], "args": []}
            req = make_request(request_id="req-ok", write_mode="scoped_write", allowed_paths=["src"], client_kind="antigravity")
            receipt = executor.execute(req, client, ws, "ignored")
            validate_execution_receipt({k: v for k, v in receipt.items() if k != "version"})
            self.assertEqual(receipt["status"], "completed")
            self.assertFalse(receipt["requires_human_reconciliation"])
            self.assertFalse(receipt["replay_permitted"])
            self.assertEqual(receipt["artifacts"][0]["ref"], "src/main.py")
            self.assertTrue((handoff / f"{receipt['receipt_id']}.json").is_file())

            # 2. Write outside allowed_paths (docs/keep.md) fails with human reconciliation & preserves workspace.
            script_oob = (
                "import pathlib; "
                "pathlib.Path('docs/keep.md').write_text('oops\\n', encoding='utf-8')"
            )
            client_oob = {"kind": "antigravity", "command": [sys.executable, "-c", script_oob], "args": []}
            req_oob = make_request(
                request_id="req-oob", write_mode="scoped_write", allowed_paths=["src"], client_kind="antigravity", issue_number=11
            )
            receipt_oob = executor.execute(req_oob, client_oob, ws, "ignored")
            self.assertEqual(receipt_oob["status"], "failed")
            self.assertTrue(receipt_oob["requires_human_reconciliation"])
            self.assertIn("docs/keep.md", receipt_oob["summary"])
            self.assertEqual((ws / "docs" / "keep.md").read_text(encoding="utf-8"), "oops\n")

            # 3. read_only violation fails with human reconciliation.
            script_ro = "import pathlib; pathlib.Path('src/ro.txt').write_text('bad', encoding='utf-8')"
            client_ro = {"kind": "antigravity", "command": [sys.executable, "-c", script_ro], "args": []}
            req_ro = make_request(
                request_id="req-ro", write_mode="read_only", allowed_paths=[], client_kind="antigravity", issue_number=12
            )
            receipt_ro = executor.execute(req_ro, client_ro, ws, "ignored")
            self.assertEqual(receipt_ro["status"], "failed")
            self.assertTrue(receipt_ro["requires_human_reconciliation"])

    def test_base_commit_drift_blocks_pre_launch_without_running_agent(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ws = root / "repo"
            ws.mkdir()
            subprocess.run(["git", "-C", str(ws), "init"], check=True, capture_output=True)
            subprocess.run(["git", "-C", str(ws), "config", "user.name", "Test"], check=True)
            subprocess.run(["git", "-C", str(ws), "config", "user.email", "test@example.com"], check=True)
            (ws / "a.txt").write_text("hello\n", encoding="utf-8")
            subprocess.run(["git", "-C", str(ws), "add", "a.txt"], check=True)
            subprocess.run(["git", "-C", str(ws), "commit", "-m", "init"], check=True, capture_output=True)

            called = []
            def fail_if_called(*_args, **_kwargs):
                called.append(True)
                return {"stdout": "", "stderr": "", "exit_code": 0, "reason": None}

            store = RecordStore(root / "state.sqlite")
            executor = LocalExecutor(store, runner=fail_if_called)
            req = make_request(base_commit="f" * 40, allowed_paths=["a.txt"])
            with self.assertRaises(Conflict):
                executor.execute(req, make_stub_client(), ws, "hi")
            self.assertEqual(called, [])

    def test_timeout_parks_uncertain_blocks_replay_and_reconciles_via_cli_and_gui(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ws = root / "ws"
            (ws / "src").mkdir(parents=True)
            store = RecordStore(root / "state.sqlite")
            executor = LocalExecutor(store)
            sleep_client = {
                "kind": "antigravity",
                "command": [sys.executable, "-c", "import time; time.sleep(5)"],
                "args": [],
            }
            req1 = make_request(request_id="req-timeout-1", client_kind="antigravity", issue_number=99)
            receipt = executor.execute(req1, sleep_client, ws, "ignored", timeout=0.3)
            self.assertEqual(receipt["status"], "uncertain_execution")
            self.assertTrue(receipt["requires_human_reconciliation"])
            self.assertFalse(receipt["replay_permitted"])

            # Second attempt for same request OR same issue is blocked before launch.
            req2 = make_request(request_id="req-timeout-2", client_kind="antigravity", issue_number=99)
            with self.assertRaises(Conflict):
                executor.execute(req2, sleep_client, ws, "ignored", timeout=1)

            reconcile = ReconcileService(store)
            pending = reconcile.list_pending()
            self.assertEqual([r["receipt_id"] for r in pending["execution_receipts"]], [receipt["receipt_id"]])
            with self.assertRaises(KnowledgeError):
                reconcile.resolve(receipt["receipt_id"], "completed", "Cannot mark completed", "operator")

            # Test SettingsController + Tk GUI Human Reconciliation tab (or controller fallback if headless).
            service = Service(store, Identity.local(operator=True))
            controller = SettingsController(service)
            self.assertEqual(len(controller.pending_reconciliations()["execution_receipts"]), 1)
            tk = None
            root_tk = None
            try:
                import tkinter as tk_mod

                tk = tk_mod
                root_tk = tk.Tk()
            except Exception:
                root_tk = None
            if root_tk is not None:
                root_tk.withdraw()
                try:
                    window = SettingsWindow(root_tk, controller)
                    root_tk.update_idletasks()
                    self.assertEqual(window.reconcile_id.get(), receipt["receipt_id"])
                    window.reconcile_decision.set("confirmed_failed")
                    window.reconcile_note.set("Inspected local workspace via Tk GUI")
                    window.reconcile_button.invoke()
                    self.assertEqual(window.reconcile_id.get(), "")
                    self.assertIn("confirmed_failed", window.reconcile_status.get())
                finally:
                    root_tk.destroy()
            else:
                record = controller.resolve_reconciliation(
                    receipt["receipt_id"], "confirmed_failed", "Headless reconciliation"
                )
                self.assertEqual(record["decision"], "confirmed_failed")

            # Receipt remains immutable `uncertain_execution` even after human reconciliation.
            persisted = ReceiptStore(store).get_receipt(receipt["receipt_id"])
            self.assertEqual(persisted["status"], "uncertain_execution")
            with self.assertRaises(Conflict):
                reconcile.resolve(receipt["receipt_id"], "confirmed_abandoned", "Duplicate", "operator")

            # Export handoff for sync-coordinator (#12).
            export_dir = root / "export"
            exit_code = ak_local_main(["--state", str(root / "state.sqlite"), "receipts", "export", "--out", str(export_dir)])
            self.assertEqual(exit_code, 0)
            manifest = json.loads((export_dir / "index.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["receipts"][0]["receipt_id"], receipt["receipt_id"])

    def test_legacy_inspect_readonly_and_explicit_migration_preserve_unfinished_runs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            legacy_db = root / "legacy.sqlite"
            service = Service(RecordStore(legacy_db), Identity("alice", operator=True))
            service.create_space("demo", str(root / "knowledge.git"), "team", "proj", {"alice": ["read", "write"]})
            task = service.start_task("demo", "Unfinished legacy run", "t1")
            service.store.put(
                "mailbox_run",
                "run-1",
                {
                    "schema": 1,
                    "task_id": task["id"],
                    "state": {"id": "run-1", "status": "uncertain", "phase": "author", "detail": "Timeout"},
                    "messages": [{"message_id": "run-1:r1:author", "status": "uncertain", "recipient_role": "codex"}],
                    "cancelled": False,
                    "paused": False,
                },
            )
            # Checkpoint WAL so we verify inspect leaves file bytes and directory untouched.
            with service.store.connection() as db:
                db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
                db.execute("PRAGMA journal_mode=DELETE")

            before_bytes = legacy_db.read_bytes()
            before_files = sorted(p.name for p in root.iterdir())
            inspected = inspect_legacy_state(legacy_db)
            after_files = sorted(p.name for p in root.iterdir())
            self.assertEqual(before_files, after_files)
            self.assertEqual(hashlib.sha256(before_bytes).hexdigest(), hashlib.sha256(legacy_db.read_bytes()).hexdigest())
            self.assertEqual(len(inspected["active_mailbox_runs"]), 1)
            self.assertEqual(inspected["active_mailbox_runs"][0]["status"], "uncertain")

            migrated_db = root / "migrated" / "local.sqlite"
            migrated = migrate_legacy_state(legacy_db, migrated_db)
            self.assertTrue(migrated_db.is_file())
            self.assertTrue(Path(migrated["manifest"]).is_file())
            self.assertEqual(migrated["preserved_unfinished"]["active_mailbox_runs"][0]["status"], "uncertain")
            with self.assertRaises(Conflict):
                migrate_legacy_state(legacy_db, migrated_db)

    def test_outage_does_not_block_mailbox_scheduler(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ws = root / "src_repo"
            ws.mkdir()
            subprocess.run(["git", "-C", str(ws), "init"], check=True, capture_output=True)
            subprocess.run(["git", "-C", str(ws), "config", "user.name", "Test"], check=True)
            subprocess.run(["git", "-C", str(ws), "config", "user.email", "test@example.com"], check=True)
            (ws / "f.py").write_text("print(1)\n", encoding="utf-8")
            subprocess.run(["git", "-C", str(ws), "add", "f.py"], check=True)
            subprocess.run(["git", "-C", str(ws), "commit", "-m", "init"], check=True, capture_output=True)

            state = root / "state.sqlite"
            service = Service(RecordStore(state), Identity.local(operator=True))
            service.create_space("demo", str(root / "knowledge.git"), "team", "proj", {service.identity.name: ["read", "write"]})
            config = {
                "state": str(state),
                "space_id": "demo",
                "source": str(ws),
                "task": "Offline test",
                "author": {"kind": "codex", "command": ["codex"], "cwd": str(ws)},
                "reviewer": {"kind": "claude", "command": ["claude"], "cwd": str(ws)},
            }
            old_token = os.environ.pop("GH_TOKEN", None)
            old_proxy = os.environ.get("HTTPS_PROXY")
            os.environ["HTTPS_PROXY"] = "http://127.0.0.1:1"
            try:
                scheduler = Scheduler.create(root / "run", config)
                dry = scheduler.step(dry_run=True)
                self.assertEqual(dry["status"], "ready")
            finally:
                if old_token is not None:
                    os.environ["GH_TOKEN"] = old_token
                if old_proxy is None:
                    os.environ.pop("HTTPS_PROXY", None)
                else:
                    os.environ["HTTPS_PROXY"] = old_proxy

    def test_legacy_entrypoints_warn_deprecation_and_alias_live_modules(self):
        import agent_knowledge.cli as legacy_cli
        import agent_knowledge.scheduler as legacy_scheduler
        import agent_knowledge_local.scheduler as local_scheduler
        from agent_knowledge._compat import coordinate_main, schedule_main

        self.assertIs(legacy_scheduler, local_scheduler)
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always", DeprecationWarning)
            with self.assertRaises(SystemExit):
                legacy_cli.main(["--help"])
            with self.assertRaises(SystemExit):
                coordinate_main(["--help"])
            with self.assertRaises(SystemExit):
                schedule_main(["--help"])
        messages = [str(w.message) for w in caught if issubclass(w.category, DeprecationWarning)]
        self.assertTrue(any("'ak' is deprecated since 0.2.0" in m and "1.0.0" in m and "ak-local" in m for m in messages))
        self.assertTrue(any("'ak-coordinate' is deprecated since 0.2.0" in m for m in messages))
        self.assertTrue(any("'ak-schedule' is deprecated since 0.2.0" in m for m in messages))

    def test_interrupted_started_attempt_blocks_replay_and_surfaces_for_reconciliation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ws = root / "ws"
            (ws / "src").mkdir(parents=True)
            store = RecordStore(root / "state.sqlite")

            # Case 1: Interruption after on_started() (e.g. KeyboardInterrupt before final receipt persistence)
            launches = []

            def interrupted_runner(argv, cwd, stdin_text, timeout, stopped, on_started=None, env=None):
                launches.append("interrupted")
                if on_started is not None:
                    on_started(12345)
                (Path(cwd) / "src" / "partial.py").write_text("partial = True\n", encoding="utf-8")
                raise KeyboardInterrupt("Simulated host interruption after launch")

            req = make_request(request_id="req-interrupt-1", issue_number=101)
            client = make_stub_client()
            with self.assertRaises(KeyboardInterrupt):
                LocalExecutor(store, runner=interrupted_runner).execute(req, client, ws, "write partial")

            pending = ReconcileService(store).list_pending()
            self.assertEqual(len(pending["execution_receipts"]), 1)
            materialized = pending["execution_receipts"][0]
            self.assertEqual(materialized["status"], "uncertain_execution")
            self.assertTrue(materialized["requires_human_reconciliation"])
            self.assertFalse(materialized["replay_permitted"])

            def success_runner(*_args, **_kwargs):
                launches.append("replay")
                return {"stdout": "", "stderr": "", "exit_code": 0, "reason": None}

            with self.assertRaisesRegex(Conflict, "automatic replay is forbidden"):
                LocalExecutor(store, runner=success_runner).execute(req, client, ws, "retry")
            self.assertEqual(launches, ["interrupted"])

            ReconcileService(store).resolve(
                materialized["receipt_id"], "confirmed_failed", "Inspected partial write", "operator"
            )
            self.assertEqual(
                ReceiptStore(store).get_receipt(materialized["receipt_id"])["status"],
                "uncertain_execution",
            )

            # Case 2: Abrupt kill (launched attempt persisted, no receipt yet, execute() called before list_pending())
            req2 = make_request(request_id="req-interrupt-2", issue_number=102)
            ReceiptStore(store).record_request(req2)
            store.put(
                "execution_attempt",
                "exec-hardkill-102",
                {
                    "id": "exec-hardkill-102",
                    "request_id": "req-interrupt-2",
                    "task_ref": {
                        "repository": req2["task_ref"]["repository"],
                        "issue_number": 102,
                        "task_digest": req2["task_ref"]["task_digest"],
                    },
                    "executor": dict(req2["executor"]),
                    "knowledge_ref_used": None,
                    "status": "launched",
                },
            )
            with self.assertRaisesRegex(Conflict, "automatic replay is forbidden"):
                LocalExecutor(store, runner=success_runner).execute(req2, client, ws, "retry after hard kill")
            self.assertEqual(launches, ["interrupted"])
            pending2 = ReconcileService(store).list_pending()["execution_receipts"]
            self.assertEqual([r["receipt_id"] for r in pending2], ["exec-hardkill-102"])


if __name__ == "__main__":
    unittest.main()
