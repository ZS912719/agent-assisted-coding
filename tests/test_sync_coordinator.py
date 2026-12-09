"""Tests for decoupled sync-coordinator: AST isolation, outage continuity, reconciliation, and coalescing."""

import ast
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
for rel in ("packages/shared-contracts", "packages/github-collaboration", "packages/sync-coordinator"):
    p = str(ROOT / rel)
    if p not in sys.path:
        sys.path.insert(0, p)

from agent_knowledge_contracts import canonical_digest
from agent_knowledge_github import CollaborationTools, GitHubError, compute_task_digest
from agent_knowledge_sync import SyncCoordinator, SyncQueueStore

FORBIDDEN_SYNC_IMPORTS = {
    "agent_knowledge",
    "agent_knowledge_local",
    "subprocess",
    "sqlite3",
    "pty",
    "multiprocessing",
    "ctypes",
    "signal",
    "adapters",
    "scheduler",
    "coordinator",
    "mailbox",
    "remote",
    "host",
}


class FakeSyncAPI:
    def __init__(self, login="octo-dev", repo="owner/repo"):
        self.login = login
        self.repo = repo
        self.issue = {
            "number": 12,
            "title": "Sync outage issue",
            "body": "Initial task body",
            "state": "open",
            "html_url": "https://github.com/owner/repo/issues/12",
            "updated_at": "2026-12-07T10:00:00Z",
        }
        self.pr = {
            "number": 20,
            "title": "Candidate PR",
            "body": "Closes #12",
            "state": "open",
            "html_url": "https://github.com/owner/repo/pull/20",
            "updated_at": "2026-12-07T10:00:00Z",
            "base": {"ref": "main", "sha": "a" * 40, "repo": {"full_name": repo}},
            "head": {"ref": "feat/sync", "sha": "b" * 40, "repo": {"full_name": repo}},
        }
        self.comments = []
        self.writes = []
        self.mode = "online"  # online | offline | timeout_after_write | auth_denied | rate_limited
        self.next_id = 500

    def task_digest(self):
        return compute_task_digest(self.issue)

    def pages(self, path):
        if "/comments" in path:
            return [dict(c) for c in self.comments]
        raise AssertionError(f"Unexpected pages: {path}")

    def request(self, method, path, data=None):
        if self.mode == "offline":
            if method == "GET":
                raise GitHubError("GitHub request failed; remote service unavailable", code="unavailable_offline")
            raise GitHubError("GitHub request failed; write outcome uncertain, inspect remote state before retrying", code="uncertain_write")
        if self.mode == "auth_denied":
            raise GitHubError("GitHub HTTP 403 permission denied", code="auth_or_permission_denied", status_code=403)
        if self.mode == "rate_limited":
            raise GitHubError("GitHub HTTP 429 rate limit exceeded", code="rate_limited", status_code=429)

        if method == "GET":
            if path == "/user":
                return {"login": self.login}
            if f"/issues/{self.issue['number']}" in path:
                return dict(self.issue)
            if f"/pulls/{self.pr['number']}" in path:
                return dict(self.pr)
            raise AssertionError(f"Unexpected GET: {path}")

        self.writes.append((method, path, data))
        if method == "POST":
            cid = self.next_id
            self.next_id += 1
            comment = {
                "id": cid,
                "user": {"login": self.login},
                "body": data["body"],
                "html_url": f"https://github.com/{self.repo}/issues/12#issuecomment-{cid}",
                "updated_at": "2026-12-07T12:00:00Z",
            }
            self.comments.append(comment)
            if self.mode == "timeout_after_write":
                raise GitHubError("Timeout after remote write; write outcome uncertain", code="uncertain_write")
            return dict(comment)
        if method == "PATCH":
            cid = int(path.rsplit("/", 1)[1])
            for c in self.comments:
                if c["id"] == cid:
                    c["body"] = data["body"]
                    c["updated_at"] = "2026-12-07T12:05:00Z"
                    if self.mode == "timeout_after_write":
                        raise GitHubError("Timeout after patch; write outcome uncertain", code="uncertain_write")
                    return dict(c)
        raise AssertionError(f"Unexpected {method}: {path}")


def _write_exec_receipt(handoff_dir, receipt_id, request_id, issue_num, task_digest, status="completed", requires_human=False):
    payload = {
        "contract_type": "execution-receipt",
        "contract_version": "1.0",
        "receipt_id": receipt_id,
        "request_id": request_id,
        "task_ref": {
            "repository": "owner/repo",
            "issue_number": issue_num,
            "task_digest": task_digest,
        },
        "executor": {"worker_id": "local-author-1", "device_id": "workstation-1"},
        "status": status,
        "requires_human_reconciliation": requires_human,
        "replay_permitted": False,
        "artifacts": [
            {
                "kind": "candidate_commit",
                "ref": "commit:" + "c" * 40,
                "sha256": "sha256:" + "d" * 64,
                "byte_length": 256,
            }
        ],
        "knowledge_ref_used": None,
        "summary": "Completed authorized local work.",
        "finished_at": "2026-12-07T11:30:00Z",
    }
    handoff_dir.mkdir(parents=True, exist_ok=True)
    (handoff_dir / f"{receipt_id}.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return payload


class SyncCoordinatorTests(unittest.TestCase):
    def test_ast_has_zero_local_execution_or_process_imports(self):
        pkg_dir = ROOT / "packages" / "sync-coordinator" / "agent_knowledge_sync"
        py_files = sorted(pkg_dir.glob("*.py"))
        self.assertGreaterEqual(len(py_files), 4)
        for path in py_files:
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        top = alias.name.split(".", 1)[0]
                        self.assertNotIn(top, FORBIDDEN_SYNC_IMPORTS, f"{path.name} imports forbidden '{top}'")
                elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
                    top = node.module.split(".", 1)[0]
                    self.assertNotIn(top, FORBIDDEN_SYNC_IMPORTS, f"{path.name} imports forbidden '{top}'")

    def test_outage_queues_offline_and_reconnect_publishes_once(self):
        api = FakeSyncAPI()
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            handoff = tmp_path / "handoff"
            _write_exec_receipt(handoff, "exec-1", "req-1", 12, api.task_digest())
            store = SyncQueueStore(tmp_path / "sync")
            tools = CollaborationTools("owner/repo", api=api, allow_writes=True)
            coord = SyncCoordinator(store, tools)

            ingested = coord.ingest_handoff_dir(handoff)
            self.assertEqual(len(ingested["ingested"]), 1)
            self.assertEqual(coord.ingest_handoff_dir(handoff)["skipped"], ["exec-1"])

            api.mode = "offline"
            t0 = datetime(2026, 12, 7, 12, 0, 0, tzinfo=timezone.utc)
            res_offline = coord.sync_once(now=t0)
            self.assertEqual(len(res_offline["unavailable_offline"]), 1)
            self.assertEqual(len(api.writes), 0)

            # Backoff defers immediate retry before 30s
            res_deferred = coord.sync_once(now=t0 + timedelta(seconds=10))
            self.assertEqual(len(res_deferred["deferred_backoff"]), 1)

            # Reconnect after backoff window -> confirms once
            api.mode = "online"
            res_online = coord.sync_once(now=t0 + timedelta(seconds=35))
            self.assertEqual(len(res_online["confirmed_remote"]), 1)
            self.assertEqual(len(api.writes), 1)
            # Subsequent run is a clean no-op
            res_again = coord.sync_once(now=t0 + timedelta(seconds=40))
            self.assertEqual(res_again["confirmed_remote"], [])
            self.assertEqual(len(api.writes), 1)

    def test_accepted_write_with_client_timeout_reconciles_without_duplicate_write(self):
        api = FakeSyncAPI()
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            handoff = tmp_path / "handoff"
            _write_exec_receipt(handoff, "exec-timeout", "req-timeout", 12, api.task_digest())
            store = SyncQueueStore(tmp_path / "sync")
            coord = SyncCoordinator(store, CollaborationTools("owner/repo", api=api, allow_writes=True))
            sync_id = coord.ingest_handoff_dir(handoff)["ingested"][0]

            api.mode = "timeout_after_write"
            res1 = coord.sync_once()
            self.assertEqual(res1["reconciling"], [sync_id])
            self.assertEqual(len(api.writes), 1)
            self.assertEqual(len(api.comments), 1)

            # Connectivity returns: automatic GET matches operation_id + payload_digest -> confirmed_remote, 0 new writes
            api.mode = "online"
            res2 = coord.sync_once()
            self.assertEqual(res2["confirmed_remote"], [sync_id])
            self.assertEqual(len(api.writes), 1)
            rec = store.get_record(sync_id)
            self.assertEqual(rec["receipt"]["sync_status"], "confirmed_remote")
            self.assertEqual(rec["receipt"]["remote_evidence"]["observed_comment_id"], 500)

    def test_confirmed_absent_and_ambiguous_remote_require_human_action_by_default(self):
        api = FakeSyncAPI()
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            handoff = tmp_path / "handoff"
            _write_exec_receipt(handoff, "exec-absent", "req-absent", 12, api.task_digest())
            store = SyncQueueStore(tmp_path / "sync")
            coord = SyncCoordinator(store, CollaborationTools("owner/repo", api=api, allow_writes=True))
            sync_id = coord.ingest_handoff_dir(handoff)["ingested"][0]

            # Simulate post-write timeout where comment did NOT land remotely
            api.mode = "offline"
            # Force into reconciling as if POST timed out before server accepted
            rec = store.get_record(sync_id)
            rec["receipt"]["sync_status"] = "reconciling"
            store.put_record(rec)

            api.mode = "online"
            res = coord.sync_once(allow_repost_confirmed_absent=False)
            self.assertEqual(res["human_action_required"], [sync_id])
            rec = store.get_record(sync_id)
            self.assertEqual(rec["receipt"]["sync_status"], "ambiguous_remote")
            self.assertTrue(rec["receipt"]["requires_human_action"])
            self.assertEqual(rec["note"], "confirmed_absent_requires_human_reconfirmation")

            # Explicit human authorization allows repost once
            coord.resolve_human(sync_id, "authorize_repost", "Confirmed absent on GitHub; safe to post once.", "octo-dev")
            res2 = coord.sync_once()
            self.assertEqual(res2["confirmed_remote"], [sync_id])
            self.assertEqual(len(api.writes), 1)

    def test_stale_revision_auth_failure_uncertain_execution_and_intent_coalescing(self):
        api = FakeSyncAPI()
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            handoff = tmp_path / "handoff"
            stale_digest = api.task_digest()
            _write_exec_receipt(handoff, "exec-stale", "req-stale", 12, stale_digest)
            _write_exec_receipt(
                handoff,
                "exec-uncertain",
                "req-uncertain",
                12,
                stale_digest,
                status="uncertain_execution",
                requires_human=True,
            )
            store = SyncQueueStore(tmp_path / "sync")
            coord = SyncCoordinator(store, CollaborationTools("owner/repo", api=api, allow_writes=True))
            coord.ingest_handoff_dir(handoff)

            # 1. Uncertain execution is ALWAYS human-action-required and cannot be auto-reposted
            uncertain_rec = store.find_by_execution_receipt("exec-uncertain")
            self.assertTrue(uncertain_rec["receipt"]["requires_human_action"])
            with self.assertRaisesRegex(ValueError, "uncertain_execution"):
                coord.resolve_human(
                    uncertain_rec["receipt"]["sync_id"],
                    "authorize_repost",
                    "Try again",
                    "octo-dev",
                )

            # 2. Remote Issue body changes -> conflict_stale_revision, no overwrite
            api.issue["body"] = "Changed requirements on GitHub!"
            res_stale = coord.sync_once()
            stale_rec = store.find_by_execution_receipt("exec-stale")
            self.assertEqual(stale_rec["receipt"]["sync_status"], "conflict_stale_revision")
            self.assertTrue(stale_rec["receipt"]["requires_human_action"])
            self.assertIn(stale_rec["receipt"]["sync_id"], res_stale["human_action_required"])
            self.assertEqual(len(api.writes), 0)

            # 3. Auth failure stops automatic retries (distinct from rate limit / offline)
            intent_a = coord.enqueue_progress_intent(
                "req-int-1", "owner/repo", 12, api.task_digest(), "todo", "w1", "d1", "Starting"
            )
            intent_b = coord.enqueue_progress_intent(
                "req-int-1", "owner/repo", 12, api.task_digest(), "in_progress", "w1", "d1", "Working now"
            )
            self.assertEqual(intent_b["superseded"], [intent_a["sync_id"]])
            self.assertEqual(store.get_record(intent_a["sync_id"])["superseded_by"], intent_b["sync_id"])

            api.mode = "auth_denied"
            coord.sync_once()
            rec_b = store.get_record(intent_b["sync_id"])
            self.assertEqual(rec_b["receipt"]["sync_status"], "auth_or_permission_denied")
            self.assertTrue(rec_b["receipt"]["requires_human_action"])
            self.assertGreaterEqual(len(coord.status()["human_action_required"]), 2)

    def test_repository_mismatch_is_blocked_without_remote_write(self):
        api = FakeSyncAPI(repo="other/repo")
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            store = SyncQueueStore(tmp_path / "sync")
            wrong_tools = CollaborationTools("other/repo", api=api, allow_writes=True)
            coord = SyncCoordinator(store, wrong_tools)

            queued = coord.enqueue_progress_intent(
                "req-repo-1",
                "owner/repo",
                12,
                api.task_digest(),
                "in_progress",
                "w1",
                "d1",
                "Should not publish to other/repo",
            )
            res = coord.sync_once()
            self.assertEqual(res["human_action_required"], [queued["sync_id"]])
            self.assertEqual(len(api.writes), 0)
            rec = store.get_record(queued["sync_id"])
            self.assertEqual(rec["receipt"]["sync_status"], "conflict_stale_revision")
            self.assertTrue(rec["receipt"]["requires_human_action"])

            # Also blocks reconciling items targeting a different repository
            rec["receipt"]["sync_status"] = "reconciling"
            rec["receipt"]["requires_human_action"] = False
            store.put_record(rec)
            res2 = coord.sync_once()
            self.assertEqual(res2["human_action_required"], [queued["sync_id"]])
            self.assertEqual(store.get_record(queued["sync_id"])["receipt"]["sync_status"], "conflict_stale_revision")

    def test_stale_queued_intent_does_not_overwrite_newer_remote_result(self):
        api = FakeSyncAPI()
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            store = SyncQueueStore(tmp_path / "sync")
            tools = CollaborationTools("owner/repo", api=api, allow_writes=True)
            coord = SyncCoordinator(store, tools)

            # 1. Queue an older in_progress intent while offline
            t0 = datetime(2026, 12, 7, 12, 0, 0, tzinfo=timezone.utc)
            old_intent = coord.enqueue_progress_intent(
                "req-old-1",
                "owner/repo",
                12,
                api.task_digest(),
                "in_progress",
                "w1",
                "d1",
                "Old in-progress update",
                now=t0,
            )

            # 2. Independently publish a newer 'done' result remotely with another operation_id
            tools.report_progress(12, "done", "w1", "d1", "Finished externally", operation_id="op-external-done")
            self.assertEqual(len(api.writes), 1)

            # 3. Processing old_intent must refuse overwriting the newer remote result
            res = coord.sync_once(now=t0 + timedelta(seconds=5))
            self.assertEqual(res["human_action_required"], [old_intent["sync_id"]])
            self.assertEqual(len(api.writes), 1)
            rec = store.get_record(old_intent["sync_id"])
            self.assertEqual(rec["receipt"]["sync_status"], "conflict_stale_revision")
            self.assertTrue(rec["receipt"]["requires_human_action"])
            self.assertIn("Finished externally", api.comments[0]["body"])

            # 4. Ordered progression within the same queue still PATCHes cleanly
            api2 = FakeSyncAPI()
            store2 = SyncQueueStore(tmp_path / "sync2")
            coord2 = SyncCoordinator(store2, CollaborationTools("owner/repo", api=api2, allow_writes=True))
            first = coord2.enqueue_progress_intent(
                "req-seq", "owner/repo", 12, api2.task_digest(), "in_progress", "w1", "d1", "Step 1", now=t0
            )
            self.assertEqual(coord2.sync_once(now=t0)["confirmed_remote"], [first["sync_id"]])
            handoff2 = tmp_path / "handoff2"
            _write_exec_receipt(handoff2, "exec-seq-2", "req-seq", 12, api2.task_digest())
            second_id = coord2.ingest_handoff_dir(handoff2, now=t0 + timedelta(seconds=10))["ingested"][0]
            self.assertEqual(coord2.sync_once(now=t0 + timedelta(seconds=15))["confirmed_remote"], [second_id])
            self.assertEqual([w[0] for w in api2.writes], ["POST", "PATCH"])

    def test_reconciling_honors_backoff_and_escalates_at_max_attempts(self):
        api = FakeSyncAPI()
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            handoff = tmp_path / "handoff"
            _write_exec_receipt(handoff, "exec-rec-bound", "req-rec-bound", 12, api.task_digest())
            store = SyncQueueStore(tmp_path / "sync")
            coord = SyncCoordinator(store, CollaborationTools("owner/repo", api=api, allow_writes=True))
            sync_id = coord.ingest_handoff_dir(handoff)["ingested"][0]

            t0 = datetime(2026, 12, 7, 13, 0, 0, tzinfo=timezone.utc)
            api.mode = "timeout_after_write"
            self.assertEqual(coord.sync_once(now=t0)["reconciling"], [sync_id])
            self.assertEqual(store.get_record(sync_id)["attempt_count"], 1)

            # Switch offline and repeatedly call sync_once at same t0 -> backoff defers after first read failure
            api.mode = "offline"
            res_fail_1 = coord.sync_once(now=t0)
            self.assertEqual(res_fail_1["reconciling"], [sync_id])
            self.assertEqual(store.get_record(sync_id)["attempt_count"], 2)

            res_deferred = coord.sync_once(now=t0)
            self.assertEqual(res_deferred["deferred_backoff"], [sync_id])
            self.assertEqual(store.get_record(sync_id)["attempt_count"], 2)

            # Advance clock past backoff until max_attempts (10) -> escalates to ambiguous_remote
            cur = t0
            for _ in range(20):
                cur += timedelta(minutes=15)
                coord.sync_once(now=cur)
                rec = store.get_record(sync_id)
                if rec["receipt"]["requires_human_action"]:
                    break
            rec = store.get_record(sync_id)
            self.assertEqual(rec["attempt_count"], rec["max_attempts"])
            self.assertEqual(rec["receipt"]["sync_status"], "ambiguous_remote")
            self.assertTrue(rec["receipt"]["requires_human_action"])

    def test_same_second_intent_cannot_overwrite_subsequent_completion_regardless_of_id_order(self):
        same_ts = datetime(2026, 12, 7, 21, 0, 0, tzinfo=timezone.utc)
        for intent_sync_id, receipt_sync_id in (
            ("sync-z-old-intent", "sync-a-new-receipt"),
            ("sync-a-old-intent", "sync-z-new-receipt"),
        ):
            with self.subTest(intent_sync_id=intent_sync_id, receipt_sync_id=receipt_sync_id):
                # 1. Normal ingestion of an execution_receipt supersedes an older pending intent in the same second.
                api = FakeSyncAPI()
                with tempfile.TemporaryDirectory() as tmp:
                    tmp_path = Path(tmp)
                    store = SyncQueueStore(tmp_path / "sync-ingest")
                    coord = SyncCoordinator(store, CollaborationTools("owner/repo", api=api, allow_writes=True))
                    queued = coord.enqueue_progress_intent(
                        "req-same-sec",
                        "owner/repo",
                        12,
                        api.task_digest(),
                        "in_progress",
                        "w1",
                        "d1",
                        "Working in same second",
                        now=same_ts,
                    )
                    handoff = tmp_path / "handoff"
                    _write_exec_receipt(handoff, "exec-same-sec", "req-same-sec", 12, api.task_digest())
                    ingested_id = coord.ingest_handoff_dir(handoff, now=same_ts)["ingested"][0]

                    self.assertEqual(store.get_record(queued["sync_id"])["superseded_by"], ingested_id)
                    out = coord.sync_once(now=same_ts)
                    self.assertEqual(out["confirmed_remote"], [ingested_id])
                    self.assertEqual(len(api.writes), 1)
                    self.assertIn("in_review", api.comments[0]["body"])
                    self.assertIn("Completed authorized local work.", api.comments[0]["body"])

                # 2. Even if both items remain unsuperseded in the queue at the exact same timestamp
                #    and regardless of sync_id alphabetical sort order, sequence + source_kind prevents regression.
                api_direct = FakeSyncAPI()
                with tempfile.TemporaryDirectory() as tmp:
                    tmp_path = Path(tmp)
                    store_direct = SyncQueueStore(tmp_path / "sync-direct")
                    tools_direct = CollaborationTools("owner/repo", api=api_direct, allow_writes=True)
                    coord_direct = SyncCoordinator(store_direct, tools_direct)
                    from agent_knowledge_contracts import validate_synchronization_receipt
                    from agent_knowledge_github import progress_payload_digest

                    same_iso = "2026-12-07T21:00:00Z"
                    digest_intent = progress_payload_digest("in_progress", "w1", "d1", "Working", [])
                    digest_done = progress_payload_digest("in_review", "w1", "d1", "Completed!", [])

                    rec_intent = {
                        "receipt": validate_synchronization_receipt(
                            {
                                "contract_type": "synchronization-receipt",
                                "contract_version": "1.0",
                                "sync_id": intent_sync_id,
                                "source_kind": "progress_intent",
                                "execution_receipt_id": None,
                                "request_id": "req-order",
                                "operation_id": "op-z-intent",
                                "intended_target": {
                                    "repository": "owner/repo",
                                    "target_kind": "issue_comment",
                                    "target_number": 12,
                                    "expected_task_digest": api_direct.task_digest(),
                                    "expected_candidate_ref": None,
                                },
                                "intended_state": "in_progress",
                                "payload_digest": f"sha256:{digest_intent}",
                                "sync_status": "pending_sync",
                                "remote_evidence": None,
                                "requires_human_action": False,
                                "last_checked_at": same_iso,
                            }
                        ),
                        "payload": {
                            "issue": 12,
                            "status": "in_progress",
                            "worker": "w1",
                            "device": "d1",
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
                    rec_done = {
                        "receipt": validate_synchronization_receipt(
                            {
                                "contract_type": "synchronization-receipt",
                                "contract_version": "1.0",
                                "sync_id": receipt_sync_id,
                                "source_kind": "execution_receipt",
                                "execution_receipt_id": "exec-order",
                                "request_id": "req-order",
                                "operation_id": "op-a-done",
                                "intended_target": {
                                    "repository": "owner/repo",
                                    "target_kind": "issue_comment",
                                    "target_number": 12,
                                    "expected_task_digest": api_direct.task_digest(),
                                    "expected_candidate_ref": None,
                                },
                                "intended_state": "in_review",
                                "payload_digest": f"sha256:{digest_done}",
                                "sync_status": "pending_sync",
                                "remote_evidence": None,
                                "requires_human_action": False,
                                "last_checked_at": same_iso,
                            }
                        ),
                        "payload": {
                            "issue": 12,
                            "status": "in_review",
                            "worker": "w1",
                            "device": "d1",
                            "summary": "Completed!",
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
                    # Enqueue intent first (seq=1), then completion (seq=2), WITHOUT calling supersede.
                    store_direct.put_record(rec_intent)
                    store_direct.put_record(rec_done)
                    ordered = store_direct.list_records()
                    self.assertEqual([r["receipt"]["sync_id"] for r in ordered], [intent_sync_id, receipt_sync_id])
                    self.assertLess(ordered[0]["sequence"], ordered[1]["sequence"])

                    # Force completion as already confirmed remotely (simulating completion posting first).
                    tools_direct.report_progress(12, "in_review", "w1", "d1", "Completed!", operation_id="op-a-done")
                    done_saved = store_direct.get_record(receipt_sync_id)
                    done_saved["receipt"]["sync_status"] = "confirmed_remote"
                    store_direct.put_record(done_saved)

                    res = coord_direct.sync_once(now=same_ts)
                    self.assertEqual(res["human_action_required"], [intent_sync_id])
                    self.assertEqual(store_direct.get_record(intent_sync_id)["receipt"]["sync_status"], "conflict_stale_revision")
                    self.assertEqual(len(api_direct.writes), 1)
                    self.assertIn("in_review", api_direct.comments[0]["body"])
                    self.assertIn("Completed!", api_direct.comments[0]["body"])

                # 3. Normal sequential progress in the same second (intent confirmed -> receipt synced) PATCHes cleanly.
                api_seq = FakeSyncAPI()
                with tempfile.TemporaryDirectory() as tmp:
                    tmp_path = Path(tmp)
                    store_seq = SyncQueueStore(tmp_path / "sync-seq")
                    coord_seq = SyncCoordinator(store_seq, CollaborationTools("owner/repo", api=api_seq, allow_writes=True))
                    first = coord_seq.enqueue_progress_intent(
                        "req-same-seq", "owner/repo", 12, api_seq.task_digest(), "in_progress", "w1", "d1", "Step 1", now=same_ts
                    )
                    self.assertEqual(coord_seq.sync_once(now=same_ts)["confirmed_remote"], [first["sync_id"]])
                    handoff_seq = tmp_path / "handoff-seq"
                    _write_exec_receipt(handoff_seq, "exec-same-seq-2", "req-same-seq", 12, api_seq.task_digest())
                    second_id = coord_seq.ingest_handoff_dir(handoff_seq, now=same_ts)["ingested"][0]
                    self.assertEqual(coord_seq.sync_once(now=same_ts)["confirmed_remote"], [second_id])
                    self.assertEqual([w[0] for w in api_seq.writes], ["POST", "PATCH"])
                    self.assertIn("in_review", api_seq.comments[0]["body"])

    def test_sequential_identical_payloads_with_distinct_operation_ids_preserve_truthful_evidence(self):
        t0 = datetime(2026, 12, 9, 10, 0, 0, tzinfo=timezone.utc)

        # 1. Core Issue #18 scenario: two sequential identical payloads (op-A then op-B)
        api = FakeSyncAPI()
        with tempfile.TemporaryDirectory() as tmp:
            store = SyncQueueStore(Path(tmp) / "sync")
            tools = CollaborationTools("owner/repo", api=api, allow_writes=True)
            coord = SyncCoordinator(store, tools)

            first = coord.enqueue_progress_intent(
                "req-18-a",
                "owner/repo",
                12,
                api.task_digest(),
                "in_progress",
                "w1",
                "d1",
                "Identical progress update",
                now=t0,
            )
            res1 = coord.sync_once(now=t0)
            self.assertEqual(res1["confirmed_remote"], [first["sync_id"]])
            self.assertEqual([w[0] for w in api.writes], ["POST"])

            second = coord.enqueue_progress_intent(
                "req-18-b",
                "owner/repo",
                12,
                api.task_digest(),
                "in_progress",
                "w1",
                "d1",
                "Identical progress update",
                now=t0 + timedelta(seconds=5),
            )
            self.assertNotEqual(first["operation_id"], second["operation_id"])
            res2 = coord.sync_once(now=t0 + timedelta(seconds=6))
            self.assertEqual(res2["confirmed_remote"], [second["sync_id"]])
            self.assertEqual([w[0] for w in api.writes], ["POST", "PATCH"])

            rec2 = store.get_record(second["sync_id"])
            self.assertEqual(rec2["receipt"]["sync_status"], "confirmed_remote")
            self.assertEqual(
                rec2["receipt"]["remote_evidence"]["matched_fields"],
                ["operation_id", "payload_digest", "target_number"],
            )
            remote_after = tools.inspect_remote_progress(12)
            self.assertEqual(len(remote_after["own_progress_comments"]), 1)
            self.assertEqual(remote_after["own_progress_comments"][0]["operation_id"], second["operation_id"])

        # 2a. Timeout after PATCH when op-B landed remotely reconciles cleanly with zero extra writes
        api_to_landed = FakeSyncAPI()
        with tempfile.TemporaryDirectory() as tmp:
            store = SyncQueueStore(Path(tmp) / "sync-to-landed")
            tools = CollaborationTools("owner/repo", api=api_to_landed, allow_writes=True)
            coord = SyncCoordinator(store, tools)

            first = coord.enqueue_progress_intent(
                "req-18-to1-a", "owner/repo", 12, api_to_landed.task_digest(), "in_progress", "w1", "d1", "Same", now=t0
            )
            self.assertEqual(coord.sync_once(now=t0)["confirmed_remote"], [first["sync_id"]])

            second = coord.enqueue_progress_intent(
                "req-18-to1-b", "owner/repo", 12, api_to_landed.task_digest(), "in_progress", "w1", "d1", "Same", now=t0 + timedelta(seconds=5)
            )
            api_to_landed.mode = "timeout_after_write"
            res_timeout = coord.sync_once(now=t0 + timedelta(seconds=6))
            self.assertEqual(res_timeout["reconciling"], [second["sync_id"]])
            self.assertEqual([w[0] for w in api_to_landed.writes], ["POST", "PATCH"])

            api_to_landed.mode = "online"
            res_rec = coord.sync_once(now=t0 + timedelta(seconds=7))
            self.assertEqual(res_rec["confirmed_remote"], [second["sync_id"]])
            self.assertEqual(len(api_to_landed.writes), 2)
            self.assertEqual(
                tools.inspect_remote_progress(12)["own_progress_comments"][0]["operation_id"],
                second["operation_id"],
            )

        # 2b. Timeout during PATCH when remote comment still holds op-A parks as ambiguous_remote (never falsely confirms op-B)
        api_to_missed = FakeSyncAPI()
        with tempfile.TemporaryDirectory() as tmp:
            store = SyncQueueStore(Path(tmp) / "sync-to-missed")
            tools = CollaborationTools("owner/repo", api=api_to_missed, allow_writes=True)
            coord = SyncCoordinator(store, tools)

            first = coord.enqueue_progress_intent(
                "req-18-to2-a", "owner/repo", 12, api_to_missed.task_digest(), "in_progress", "w1", "d1", "Same", now=t0
            )
            self.assertEqual(coord.sync_once(now=t0)["confirmed_remote"], [first["sync_id"]])

            second = coord.enqueue_progress_intent(
                "req-18-to2-b", "owner/repo", 12, api_to_missed.task_digest(), "in_progress", "w1", "d1", "Same", now=t0 + timedelta(seconds=5)
            )
            api_to_missed.mode = "offline"
            rec_b = store.get_record(second["sync_id"])
            rec_b["receipt"]["sync_status"] = "reconciling"
            store.put_record(rec_b)

            api_to_missed.mode = "online"
            res_ambig = coord.sync_once(now=t0 + timedelta(seconds=7))
            self.assertEqual(res_ambig["human_action_required"], [second["sync_id"]])
            saved_b = store.get_record(second["sync_id"])
            self.assertEqual(saved_b["receipt"]["sync_status"], "ambiguous_remote")
            self.assertTrue(saved_b["receipt"]["requires_human_action"])
            self.assertEqual(
                tools.inspect_remote_progress(12)["own_progress_comments"][0]["operation_id"],
                first["operation_id"],
            )

        # 3. External identical-payload comment outside queue still triggers conflict_stale_revision with 0 writes
        api_ext = FakeSyncAPI()
        with tempfile.TemporaryDirectory() as tmp:
            store = SyncQueueStore(Path(tmp) / "sync-ext")
            tools = CollaborationTools("owner/repo", api=api_ext, allow_writes=True)
            coord = SyncCoordinator(store, tools)

            tools.report_progress(12, "in_progress", "w1", "d1", "Identical progress update", operation_id="op-external")
            self.assertEqual(len(api_ext.writes), 1)
            queued = coord.enqueue_progress_intent(
                "req-18-ext",
                "owner/repo",
                12,
                api_ext.task_digest(),
                "in_progress",
                "w1",
                "d1",
                "Identical progress update",
                now=t0,
            )
            res_ext = coord.sync_once(now=t0 + timedelta(seconds=5))
            self.assertEqual(res_ext["human_action_required"], [queued["sync_id"]])
            self.assertEqual(len(api_ext.writes), 1)
            saved_ext = store.get_record(queued["sync_id"])
            self.assertEqual(saved_ext["receipt"]["sync_status"], "conflict_stale_revision")
            self.assertTrue(saved_ext["receipt"]["requires_human_action"])

        # 4. Defensive guard: if report_progress returns stale operation_id, SyncCoordinator never marks operation_id matched
        api_guard = FakeSyncAPI()
        with tempfile.TemporaryDirectory() as tmp:
            store = SyncQueueStore(Path(tmp) / "sync-guard")
            tools = CollaborationTools("owner/repo", api=api_guard, allow_writes=True)
            coord = SyncCoordinator(store, tools)

            first = coord.enqueue_progress_intent(
                "req-18-g1", "owner/repo", 12, api_guard.task_digest(), "in_progress", "w1", "d1", "Same", now=t0
            )
            self.assertEqual(coord.sync_once(now=t0)["confirmed_remote"], [first["sync_id"]])

            second = coord.enqueue_progress_intent(
                "req-18-g2", "owner/repo", 12, api_guard.task_digest(), "in_progress", "w1", "d1", "Same", now=t0 + timedelta(seconds=5)
            )

            class StaleReturningTools:
                def __init__(self, inner, stale_op):
                    self._inner = inner
                    self._stale_op = stale_op
                    self.repository = inner.repository

                def inspect_remote_progress(self, issue):
                    return self._inner.inspect_remote_progress(issue)

                def get_pull_request(self, pr_number):
                    return self._inner.get_pull_request(pr_number)

                def report_progress(self, issue, status, worker, device, summary, artifacts=None, operation_id=None):
                    return {
                        "repository": self.repository,
                        "issue": issue,
                        "changed": False,
                        "comment_id": 500,
                        "comment_url": "https://github.com/owner/repo/issues/12#issuecomment-500",
                        "updated_at": "2026-12-09T10:00:05Z",
                        "digest": self._inner.inspect_remote_progress(issue)["own_progress_comments"][0]["content_digest_hex"],
                        "operation_id": self._stale_op,
                    }

            coord_guard = SyncCoordinator(store, StaleReturningTools(tools, first["operation_id"]))
            res_guard = coord_guard.sync_once(now=t0 + timedelta(seconds=6))
            self.assertEqual(res_guard["human_action_required"], [second["sync_id"]])
            saved_guard = store.get_record(second["sync_id"])
            self.assertEqual(saved_guard["receipt"]["sync_status"], "ambiguous_remote")
            self.assertTrue(saved_guard["receipt"]["requires_human_action"])
            self.assertNotIn("operation_id", saved_guard["receipt"]["remote_evidence"]["matched_fields"])
            self.assertEqual(
                saved_guard["receipt"]["remote_evidence"]["matched_fields"],
                ["payload_digest", "target_number"],
            )


if __name__ == "__main__":
    unittest.main()
