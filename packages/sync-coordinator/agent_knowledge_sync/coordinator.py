"""Decoupled outage queue and remote-state reconciliation coordinator for agent-collab."""

from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import uuid

from agent_knowledge_contracts import (
    IN_FLIGHT_INTENDED_STATES,
    INTENDED_STATES,
    canonical_digest,
    normalize_relative_path,
    validate_execution_receipt,
    validate_knowledge_proposal,
    validate_synchronization_receipt,
)
from agent_knowledge_github import (
    GitHubError,
    progress_payload_digest,
    verify_proposal_against_remote,
)

from .store import DEFAULT_MAX_ATTEMPTS, backoff_delay_seconds

HUMAN_SYNC_DECISIONS = frozenset({"acknowledge_remote", "discard_stale", "authorize_repost"})


def _utc_now(now=None):
    if now is None:
        return datetime.now(timezone.utc)
    if isinstance(now, str):
        return datetime.fromisoformat(now.replace("Z", "+00:00"))
    return now


def _iso(dt):
    return dt.astimezone(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _new_id(prefix):
    return f"{prefix}-{uuid.uuid4().hex[:16]}"


class SyncCoordinator:
    """Unidirectional bridge reading local execution receipts and calling process-free GitHub APIs."""

    def __init__(self, queue_store, github_tools):
        self.queue = queue_store
        self.github = github_tools

    def prepare_handoff_receipts(self, handoff_dir, expected_repository=None):
        """Validate handoff directory layout, paths and all execution-receipts before mutating queue state."""
        requested = Path(handoff_dir).absolute()
        if requested.is_symlink():
            raise ValueError("Handoff directory must not be a symbolic link")
        source_dir = Path(handoff_dir).resolve()
        if not source_dir.is_dir():
            raise ValueError(f"Handoff directory does not exist: {source_dir}")

        index_file = source_dir / "index.json"
        if index_file.exists():
            if index_file.is_symlink() or not index_file.is_file():
                raise ValueError("Handoff index.json must be a regular file")
            manifest = json.loads(index_file.read_text(encoding="utf-8"))
            if not isinstance(manifest, dict):
                raise ValueError("Handoff index.json must be a JSON object")
            entries = manifest.get("receipts", [])
            if not isinstance(entries, list):
                raise ValueError("Handoff index.json receipts must be a list")
            paths = []
            for entry in entries:
                if not isinstance(entry, dict):
                    raise ValueError("Handoff index entry must be an object")
                rel = normalize_relative_path(entry.get("file"))
                if not rel.endswith(".json"):
                    raise ValueError("Handoff receipt entry must reference a JSON file")
                cursor = source_dir
                for part in rel.split("/"):
                    cursor = cursor / part
                    if cursor.is_symlink():
                        raise ValueError("Handoff receipt path must not contain symbolic links")
                resolved = cursor.resolve()
                if not resolved.is_relative_to(source_dir) or not resolved.is_file():
                    raise ValueError(f"Handoff receipt file not found inside handoff directory: {rel}")
                paths.append(resolved)
        else:
            paths = []
            for candidate in sorted(p for p in source_dir.glob("*.json") if p.name != "index.json"):
                if candidate.is_symlink() or not candidate.is_file():
                    raise ValueError("Handoff receipt files must be regular files")
                paths.append(candidate)

        validated = []
        for path in paths:
            raw = json.loads(path.read_text(encoding="utf-8"))
            exec_receipt = validate_execution_receipt(raw)
            if expected_repository is not None:
                receipt_repo = exec_receipt["task_ref"]["repository"]
                if receipt_repo.casefold() != expected_repository.casefold():
                    raise ValueError("Execution receipt repository differs from selected repository")
            validated.append(exec_receipt)
        return validated

    def ingest_handoff_dir(
        self,
        handoff_dir,
        target_kind="issue_comment",
        intended_state=None,
        expected_candidate_ref=None,
        expected_task_digest=None,
        now=None,
        expected_repository=None,
    ):
        """Read-only ingestion of v1 execution-receipt JSON files into the durable sync queue."""
        if intended_state is not None and intended_state not in INTENDED_STATES:
            raise ValueError("Invalid intended_state")
        receipts = self.prepare_handoff_receipts(handoff_dir, expected_repository=expected_repository)

        now_dt = _utc_now(now)
        now_iso = _iso(now_dt)
        ingested = []
        skipped = []
        for exec_receipt in receipts:
            receipt_id = exec_receipt["receipt_id"]
            existing = self.queue.find_by_execution_receipt(receipt_id)
            if existing is not None:
                skipped.append(receipt_id)
                continue

            status = exec_receipt["status"]
            uncertain = status == "uncertain_execution" or exec_receipt["requires_human_reconciliation"]
            if intended_state is not None:
                resolved_state = intended_state
            else:
                resolved_state = "in_review" if status == "completed" else "blocked"

            candidate_ref = expected_candidate_ref
            if candidate_ref is None:
                for artifact in exec_receipt.get("artifacts", []):
                    if artifact.get("kind") in {"candidate_commit", "pull_request"}:
                        candidate_ref = artifact.get("ref")
                        break

            task_ref = exec_receipt["task_ref"]
            executor = exec_receipt["executor"]
            artifacts = [
                a["ref"]
                for a in exec_receipt.get("artifacts", [])
                if isinstance(a.get("ref"), str) and a["ref"].startswith("https://")
            ]
            digest_hex = progress_payload_digest(
                resolved_state,
                executor["worker_id"],
                executor["device_id"],
                exec_receipt["summary"],
                artifacts,
            )
            sync_id = _new_id("sync")
            op_id = _new_id("op")
            sync_receipt = validate_synchronization_receipt(
                {
                    "contract_type": "synchronization-receipt",
                    "contract_version": "1.0",
                    "sync_id": sync_id,
                    "source_kind": "execution_receipt",
                    "execution_receipt_id": receipt_id,
                    "request_id": exec_receipt["request_id"],
                    "operation_id": op_id,
                    "intended_target": {
                        "repository": task_ref["repository"],
                        "target_kind": target_kind,
                        "target_number": task_ref["issue_number"],
                        "expected_task_digest": expected_task_digest or task_ref["task_digest"],
                        "expected_candidate_ref": candidate_ref,
                    },
                    "intended_state": resolved_state,
                    "payload_digest": f"sha256:{digest_hex}",
                    "sync_status": "pending_sync",
                    "remote_evidence": None,
                    "requires_human_action": bool(uncertain),
                    "last_checked_at": now_iso,
                }
            )
            record = {
                "receipt": sync_receipt,
                "payload": {
                    "issue": task_ref["issue_number"],
                    "status": resolved_state,
                    "worker": executor["worker_id"],
                    "device": executor["device_id"],
                    "summary": exec_receipt["summary"],
                    "artifacts": artifacts,
                },
                "linked_execution_status": status,
                "blocked_reason": "uncertain_execution_requires_human_reconciliation" if uncertain else None,
                "attempt_count": 0,
                "max_attempts": DEFAULT_MAX_ATTEMPTS,
                "next_retry_at": None,
                "superseded_by": None,
                "note": None,
                "human_resolutions": [],
                "created_at": now_iso,
            }
            self.queue.put_record(record)
            self.queue.supersede_pending_intents(
                task_ref["repository"], task_ref["issue_number"], sync_id
            )
            ingested.append(sync_id)
        return {"ingested": ingested, "skipped": skipped}

    def enqueue_progress_intent(
        self,
        request_id,
        repository,
        issue_number,
        expected_task_digest,
        intended_state,
        worker,
        device,
        summary,
        artifacts=None,
        now=None,
    ):
        """Queue an authorized in-flight progress update without blocking local execution."""
        if intended_state not in IN_FLIGHT_INTENDED_STATES:
            raise ValueError("In-flight progress_intent only supports todo, in_progress, or blocked")
        artifacts_list = [] if artifacts is None else list(artifacts)
        now_iso = _iso(_utc_now(now))
        digest_hex = progress_payload_digest(intended_state, worker, device, summary, artifacts_list)
        sync_id = _new_id("sync")
        op_id = _new_id("op")
        sync_receipt = validate_synchronization_receipt(
            {
                "contract_type": "synchronization-receipt",
                "contract_version": "1.0",
                "sync_id": sync_id,
                "source_kind": "progress_intent",
                "execution_receipt_id": None,
                "request_id": request_id,
                "operation_id": op_id,
                "intended_target": {
                    "repository": repository,
                    "target_kind": "issue_comment",
                    "target_number": issue_number,
                    "expected_task_digest": expected_task_digest,
                    "expected_candidate_ref": None,
                },
                "intended_state": intended_state,
                "payload_digest": f"sha256:{digest_hex}",
                "sync_status": "pending_sync",
                "remote_evidence": None,
                "requires_human_action": False,
                "last_checked_at": now_iso,
            }
        )
        record = {
            "receipt": sync_receipt,
            "payload": {
                "issue": issue_number,
                "status": intended_state,
                "worker": worker,
                "device": device,
                "summary": summary,
                "artifacts": artifacts_list,
            },
            "linked_execution_status": None,
            "blocked_reason": None,
            "attempt_count": 0,
            "max_attempts": DEFAULT_MAX_ATTEMPTS,
            "next_retry_at": None,
            "superseded_by": None,
            "note": None,
            "human_resolutions": [],
            "created_at": now_iso,
        }
        self.queue.put_record(record)
        superseded = self.queue.supersede_pending_intents(repository, issue_number, sync_id)
        return {"sync_id": sync_id, "operation_id": op_id, "superseded": superseded}

    def _check_repository_match(self, record, now_iso):
        receipt = record["receipt"]
        queued_repo = receipt["intended_target"]["repository"]
        configured_repo = self.github.repository
        if queued_repo.lower() != configured_repo.lower():
            receipt["sync_status"] = "conflict_stale_revision"
            receipt["requires_human_action"] = True
            receipt["last_checked_at"] = now_iso
            record["next_retry_at"] = None
            record["note"] = (
                f"Target repository mismatch: queued '{queued_repo}' does not match configured '{configured_repo}'"
            )
            self.queue.put_record(record)
            return False
        return True

    def _record_transient_reconcile_failure(self, record, error, now_dt):
        receipt = record["receipt"]
        record["attempt_count"] += 1
        if record["attempt_count"] >= record["max_attempts"]:
            receipt["sync_status"] = "ambiguous_remote"
            receipt["requires_human_action"] = True
            record["next_retry_at"] = None
            record["note"] = "Exceeded max reconciliation attempts; inspect connectivity and remote state"
        else:
            delay = backoff_delay_seconds(record["attempt_count"])
            record["next_retry_at"] = _iso(now_dt + timedelta(seconds=delay))
            record["note"] = str(error)

    def _is_known_earlier_confirmed(self, record, comment):
        receipt = record["receipt"]
        target = receipt["intended_target"]
        comment_op = comment.get("operation_id")
        comment_sha = comment.get("content_sha256")
        if not comment_op or not comment_sha:
            return False
        for other in self.queue.list_records():
            other_rcpt = other["receipt"]
            if other_rcpt["sync_id"] == receipt["sync_id"]:
                continue
            if other_rcpt["sync_status"] != "confirmed_remote":
                continue
            other_target = other_rcpt["intended_target"]
            if (
                other_target["repository"].lower() != target["repository"].lower()
                or other_target["target_number"] != target["target_number"]
            ):
                continue
            if (
                other_rcpt["operation_id"] != comment_op
                or other_rcpt["payload_digest"] != comment_sha
            ):
                continue
            if receipt["source_kind"] == "progress_intent" and other_rcpt["source_kind"] == "execution_receipt":
                return False
            rec_seq = record.get("sequence")
            other_seq = other.get("sequence")
            if (
                isinstance(rec_seq, int)
                and not isinstance(rec_seq, bool)
                and isinstance(other_seq, int)
                and not isinstance(other_seq, bool)
            ):
                if other_seq < rec_seq:
                    return True
                continue
            if other["created_at"] < record["created_at"]:
                return True
        return False

    def _check_target_freshness(self, receipt, observed_task_digest):
        target = receipt["intended_target"]
        if observed_task_digest != target["expected_task_digest"]:
            return "Remote Issue requirements changed since authorization"
        cand = target.get("expected_candidate_ref")
        if isinstance(cand, str) and cand.startswith("pr:"):
            # Format pr:<number>@<40-char-sha>
            rest = cand[3:]
            if "@" in rest:
                pr_str, expected_sha = rest.split("@", 1)
                if not pr_str.isascii() or not pr_str.isdecimal() or int(pr_str) <= 0:
                    raise ValueError("Invalid expected_candidate_ref pull request number")
                pr_data = self.github.get_pull_request(int(pr_str))["pull_request"]
                if pr_data.get("head", {}).get("sha") != expected_sha:
                    return "Pull request head revision moved since receipt creation"
        return None

    def _reconcile_remote(self, record, allow_repost_confirmed_absent, now_dt):
        receipt = record["receipt"]
        now_iso = _iso(now_dt)
        if not self._check_repository_match(record, now_iso):
            return "conflict_stale_revision"
        target_number = receipt["intended_target"]["target_number"]
        try:
            remote_info = self.github.inspect_remote_progress(target_number)
        except GitHubError as error:
            receipt["last_checked_at"] = now_iso
            if error.code == "auth_or_permission_denied":
                receipt["sync_status"] = "auth_or_permission_denied"
                receipt["requires_human_action"] = True
                record["next_retry_at"] = None
                record["note"] = str(error)
            elif error.code == "not_found":
                receipt["sync_status"] = "conflict_stale_revision"
                receipt["requires_human_action"] = True
                record["next_retry_at"] = None
                record["note"] = str(error)
            else:
                self._record_transient_reconcile_failure(record, error, now_dt)
            self.queue.put_record(record)
            return receipt["sync_status"]

        try:
            stale_reason = self._check_target_freshness(receipt, remote_info["task_digest"])
        except GitHubError as error:
            receipt["last_checked_at"] = now_iso
            if error.code == "auth_or_permission_denied":
                receipt["sync_status"] = "auth_or_permission_denied"
                receipt["requires_human_action"] = True
                record["next_retry_at"] = None
                record["note"] = str(error)
            elif error.code == "not_found":
                receipt["sync_status"] = "conflict_stale_revision"
                receipt["requires_human_action"] = True
                record["next_retry_at"] = None
                record["note"] = str(error)
            else:
                self._record_transient_reconcile_failure(record, error, now_dt)
            self.queue.put_record(record)
            return receipt["sync_status"]

        receipt["last_checked_at"] = now_iso
        if stale_reason:
            receipt["sync_status"] = "conflict_stale_revision"
            receipt["requires_human_action"] = True
            record["note"] = stale_reason
            self.queue.put_record(record)
            return "conflict_stale_revision"

        own_comments = remote_info["own_progress_comments"]
        if len(own_comments) > 1:
            receipt["sync_status"] = "ambiguous_remote"
            receipt["requires_human_action"] = True
            record["note"] = "Multiple own-author progress comments found during reconciliation"
            self.queue.put_record(record)
            return "ambiguous_remote"

        if len(own_comments) == 1:
            comment = own_comments[0]
            if (
                comment.get("operation_id") == receipt["operation_id"]
                and comment.get("content_sha256") == receipt["payload_digest"]
            ):
                receipt["sync_status"] = "confirmed_remote"
                receipt["requires_human_action"] = False
                receipt["remote_evidence"] = {
                    "observed_comment_id": int(comment.get("comment_id") or 0),
                    "observed_updated_at": comment.get("updated_at") or now_iso,
                    "matched_fields": ["operation_id", "payload_digest", "target_number"],
                }
                record["next_retry_at"] = None
                record["note"] = None
                self.queue.put_record(record)
                return "confirmed_remote"
            receipt["sync_status"] = "ambiguous_remote"
            receipt["requires_human_action"] = True
            record["note"] = "Remote progress comment does not match reconciling operation_id and payload_digest"
            self.queue.put_record(record)
            return "ambiguous_remote"

        # Confirmed absent on remote
        if not allow_repost_confirmed_absent:
            receipt["sync_status"] = "ambiguous_remote"
            receipt["requires_human_action"] = True
            record["note"] = "confirmed_absent_requires_human_reconfirmation"
            self.queue.put_record(record)
            return "ambiguous_remote"

        receipt["sync_status"] = "pending_sync"
        receipt["requires_human_action"] = False
        record["next_retry_at"] = None
        record["note"] = "Confirmed absent; authorized automatic repost"
        self.queue.put_record(record)
        return self._attempt_publish(record, now_dt)

    def _attempt_publish(self, record, now_dt):
        receipt = record["receipt"]
        now_iso = _iso(now_dt)
        if not self._check_repository_match(record, now_iso):
            return "conflict_stale_revision"
        target_number = receipt["intended_target"]["target_number"]
        try:
            remote_info = self.github.inspect_remote_progress(target_number)
            stale_reason = self._check_target_freshness(receipt, remote_info["task_digest"])
            if stale_reason:
                receipt["sync_status"] = "conflict_stale_revision"
                receipt["requires_human_action"] = True
                receipt["last_checked_at"] = now_iso
                record["next_retry_at"] = None
                record["note"] = stale_reason
                self.queue.put_record(record)
                return "conflict_stale_revision"

            own_comments = remote_info["own_progress_comments"]
            if len(own_comments) > 1:
                receipt["sync_status"] = "ambiguous_remote"
                receipt["requires_human_action"] = True
                receipt["last_checked_at"] = now_iso
                record["next_retry_at"] = None
                record["note"] = "Multiple own-author progress comments found before publish"
                self.queue.put_record(record)
                return "ambiguous_remote"
            if len(own_comments) == 1:
                existing = own_comments[0]
                if (
                    existing.get("operation_id") == receipt["operation_id"]
                    and existing.get("content_sha256") == receipt["payload_digest"]
                ):
                    receipt["sync_status"] = "confirmed_remote"
                    receipt["requires_human_action"] = False
                    receipt["remote_evidence"] = {
                        "observed_comment_id": int(existing.get("comment_id") or 0),
                        "observed_updated_at": existing.get("updated_at") or now_iso,
                        "matched_fields": ["operation_id", "payload_digest", "target_number"],
                    }
                    receipt["last_checked_at"] = now_iso
                    record["next_retry_at"] = None
                    record["note"] = None
                    self.queue.put_record(record)
                    return "confirmed_remote"
                if not self._is_known_earlier_confirmed(record, existing):
                    receipt["sync_status"] = "conflict_stale_revision"
                    receipt["requires_human_action"] = True
                    receipt["last_checked_at"] = now_iso
                    record["next_retry_at"] = None
                    record["note"] = (
                        "Remote Issue has a newer or external own-author progress result; "
                        "refusing to overwrite with queued content"
                    )
                    self.queue.put_record(record)
                    return "conflict_stale_revision"

            payload = record["payload"]
            res = self.github.report_progress(
                payload["issue"],
                payload["status"],
                payload["worker"],
                payload["device"],
                payload["summary"],
                artifacts=payload.get("artifacts"),
                operation_id=receipt["operation_id"],
            )
            matched_fields = []
            if res.get("operation_id") == receipt["operation_id"]:
                matched_fields.append("operation_id")
            if res.get("digest") == receipt["payload_digest"].removeprefix("sha256:"):
                matched_fields.append("payload_digest")
            if res.get("issue") == target_number:
                matched_fields.append("target_number")
            receipt["remote_evidence"] = {
                "observed_comment_id": int(res.get("comment_id") or 0),
                "observed_updated_at": res.get("updated_at") or now_iso,
                "matched_fields": matched_fields,
            }
            receipt["last_checked_at"] = now_iso
            record["next_retry_at"] = None
            if len(matched_fields) == 3:
                receipt["sync_status"] = "confirmed_remote"
                receipt["requires_human_action"] = False
                record["note"] = None
            elif (
                res.get("outcome") == "rejected_duplicate"
                and res.get("changed") is False
                and matched_fields == ["payload_digest", "target_number"]
            ):
                receipt["sync_status"] = "rejected_duplicate"
                receipt["requires_human_action"] = False
                record["note"] = "Duplicate content rejected without writing; remote operation_id=" + repr(res.get("operation_id"))
            else:
                receipt["sync_status"] = "ambiguous_remote"
                receipt["requires_human_action"] = True
                record["note"] = "Progress result did not verify the requested operation, payload and target"
            self.queue.put_record(record)
            return receipt["sync_status"]
        except GitHubError as error:
            receipt["last_checked_at"] = now_iso
            if error.code == "uncertain_write":
                receipt["sync_status"] = "reconciling"
                receipt["requires_human_action"] = False
                record["attempt_count"] += 1
                record["next_retry_at"] = None
                record["note"] = str(error)
            elif error.code == "auth_or_permission_denied":
                receipt["sync_status"] = "auth_or_permission_denied"
                receipt["requires_human_action"] = True
                record["note"] = str(error)
            elif error.code == "not_found":
                receipt["sync_status"] = "conflict_stale_revision"
                receipt["requires_human_action"] = True
                record["note"] = str(error)
            else:
                receipt["sync_status"] = "unavailable_offline"
                receipt["requires_human_action"] = False
                record["attempt_count"] += 1
                if record["attempt_count"] >= record["max_attempts"]:
                    receipt["sync_status"] = "ambiguous_remote"
                    receipt["requires_human_action"] = True
                    record["note"] = "Exceeded max sync attempts; inspect connectivity and remote state"
                else:
                    delay = backoff_delay_seconds(record["attempt_count"])
                    record["next_retry_at"] = _iso(now_dt + timedelta(seconds=delay))
                    record["note"] = str(error)
            self.queue.put_record(record)
            return receipt["sync_status"]
        except ValueError as error:
            receipt["last_checked_at"] = now_iso
            receipt["sync_status"] = "ambiguous_remote"
            receipt["requires_human_action"] = True
            record["note"] = str(error)
            self.queue.put_record(record)
            return "ambiguous_remote"

    def sync_once(self, allow_repost_confirmed_absent=False, now=None):
        """Process active queued items once: reconcile uncertain writes and publish pending items."""
        now_dt = _utc_now(now)
        summary = {
            "confirmed_remote": [],
            "rejected_duplicate": [],
            "reconciling": [],
            "unavailable_offline": [],
            "deferred_backoff": [],
            "human_action_required": [],
        }
        for record in self.queue.list_records():
            receipt = record["receipt"]
            sync_id = receipt["sync_id"]
            if record.get("superseded_by") is not None or receipt["sync_status"] in {"confirmed_remote", "rejected_duplicate"}:
                continue
            if receipt["requires_human_action"]:
                summary["human_action_required"].append(sync_id)
                continue

            status = receipt["sync_status"]
            if status in {"reconciling", "pending_sync", "unavailable_offline"}:
                next_retry = record.get("next_retry_at")
                if next_retry is not None and now_dt < _utc_now(next_retry):
                    summary["deferred_backoff"].append(sync_id)
                    continue
                if status == "reconciling":
                    outcome = self._reconcile_remote(record, allow_repost_confirmed_absent, now_dt)
                else:
                    outcome = self._attempt_publish(record, now_dt)
            else:
                summary["human_action_required"].append(sync_id)
                continue

            if outcome == "confirmed_remote":
                summary["confirmed_remote"].append(sync_id)
            elif outcome == "rejected_duplicate":
                summary["rejected_duplicate"].append(sync_id)
            elif outcome == "reconciling":
                summary["reconciling"].append(sync_id)
            elif outcome == "unavailable_offline":
                summary["unavailable_offline"].append(sync_id)
            else:
                summary["human_action_required"].append(sync_id)
        return summary

    def resolve_human(self, sync_id, decision, note, actor, now=None):
        """Record an explicit human resolution for a paused sync item without replaying execution."""
        if decision not in HUMAN_SYNC_DECISIONS:
            raise ValueError(f"Unsupported human sync decision: {decision}")
        if not isinstance(note, str) or not note.strip():
            raise ValueError("Resolution note must be non-empty")
        if not isinstance(actor, str) or not actor.strip():
            raise ValueError("Actor login/name must be non-empty")
        record = self.queue.get_record(sync_id)
        receipt = record["receipt"]
        if (
            decision == "authorize_repost"
            and (
                record.get("linked_execution_status") == "uncertain_execution"
                or record.get("blocked_reason") == "uncertain_execution_requires_human_reconciliation"
            )
        ):
            raise ValueError(
                "Cannot authorize automatic sync of an uncertain_execution receipt; reconcile local execution first"
            )

        now_iso = _iso(_utc_now(now))
        record["human_resolutions"].append(
            {
                "decision": decision,
                "note": note.strip(),
                "actor": actor.strip(),
                "resolved_at": now_iso,
            }
        )
        receipt["last_checked_at"] = now_iso
        if decision == "acknowledge_remote":
            receipt["sync_status"] = "confirmed_remote"
            receipt["requires_human_action"] = False
            record["next_retry_at"] = None
            record["note"] = note.strip()
        elif decision == "discard_stale":
            record["superseded_by"] = "human-discarded"
            receipt["requires_human_action"] = False
            record["note"] = note.strip()
        else:
            receipt["sync_status"] = "pending_sync"
            receipt["requires_human_action"] = False
            record["next_retry_at"] = None
            record["note"] = note.strip()
        return self.queue.put_record(record)

    def enqueue_knowledge_proposal(self, proposal, now=None):
        """Queue a validated knowledge-proposal (1.0) locally for offline-safe remote conflict checking."""
        validated = validate_knowledge_proposal(proposal)
        now_iso = _iso(_utc_now(now))
        record = {
            "proposal": validated,
            "proposal_digest": canonical_digest(validated),
            "status": "pending_check",
            "requires_human_approval": True,
            "remote_check": None,
            "last_checked_at": now_iso,
        }
        return self.queue.put_proposal(record)

    def check_knowledge_proposals(self, now=None):
        """Verify queued knowledge proposals against remote branch tip without auto-merging or force-pushing."""
        now_iso = _iso(_utc_now(now))
        results = []
        for record in self.queue.list_proposals():
            proposal = record["proposal"]
            if proposal["repository"].lower() != self.github.repository.lower():
                outcome = {
                    "proposal_id": proposal["proposal_id"],
                    "status": "conflict_stale_revision",
                    "requires_human_action": True,
                    "note": (
                        f"Proposal repository '{proposal['repository']}' does not match configured "
                        f"'{self.github.repository}'"
                    ),
                }
            else:
                outcome = verify_proposal_against_remote(self.github.api, proposal)
            record["status"] = outcome["status"]
            record["remote_check"] = outcome
            record["last_checked_at"] = now_iso
            self.queue.put_proposal(record)
            results.append(outcome)
        return results

    def status(self):
        """Return operator visibility into pending sync, offline queue, and human-action items."""
        records = self.queue.list_records()
        counts = {}
        human_items = []
        for record in records:
            receipt = record["receipt"]
            status = "superseded" if record.get("superseded_by") else receipt["sync_status"]
            counts[status] = counts.get(status, 0) + 1
            if receipt["requires_human_action"] and not record.get("superseded_by"):
                human_items.append(
                    {
                        "sync_id": receipt["sync_id"],
                        "source_kind": receipt["source_kind"],
                        "sync_status": receipt["sync_status"],
                        "execution_receipt_id": receipt.get("execution_receipt_id"),
                        "linked_execution_status": record.get("linked_execution_status"),
                        "note": record.get("note") or record.get("blocked_reason"),
                    }
                )
        proposals = [
            {
                "proposal_id": item["proposal"]["proposal_id"],
                "knowledge_branch": item["proposal"]["knowledge_branch"],
                "status": item["status"],
                "requires_human_approval": item["requires_human_approval"],
            }
            for item in self.queue.list_proposals()
        ]
        return {
            "counts": counts,
            "human_action_required": human_items,
            "proposals": proposals,
        }
