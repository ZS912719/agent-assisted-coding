"""Crash-tolerant atomic JSON queue persistence for sync-coordinator."""

import copy
import json
import os
from pathlib import Path
import tempfile

from agent_knowledge_contracts import (
    validate_knowledge_proposal,
    validate_synchronization_receipt,
)

BACKOFF_SCHEDULE_SECONDS = (30, 60, 120, 300, 600)
DEFAULT_MAX_ATTEMPTS = 10


def atomic_write_json(path, payload):
    """Persist JSON atomically via temp file + fsync + os.replace."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    encoded = json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    fd, tmp_name = tempfile.mkstemp(prefix=f".{target.name}.", suffix=".tmp", dir=str(target.parent))
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(encoded)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_path, target)
    except Exception:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)
        raise


def backoff_delay_seconds(attempt_count):
    index = max(0, min(attempt_count - 1, len(BACKOFF_SCHEDULE_SECONDS) - 1))
    return BACKOFF_SCHEDULE_SECONDS[index]


class SyncQueueStore:
    """Atomic directory-backed queue for synchronization-receipt (1.0) and knowledge-proposal (1.0)."""

    def __init__(self, sync_dir):
        self.sync_dir = Path(sync_dir).resolve()
        self.items_dir = self.sync_dir / "items"
        self.proposals_dir = self.sync_dir / "proposals"

    def put_record(self, record):
        copy_rec = copy.deepcopy(record)
        receipt = validate_synchronization_receipt(copy_rec["receipt"])
        sync_id = receipt["sync_id"]
        atomic_write_json(self.items_dir / f"{sync_id}.json", copy_rec)
        return copy_rec

    def get_record(self, sync_id):
        path = self.items_dir / f"{sync_id}.json"
        if not path.is_file():
            raise KeyError(f"Unknown synchronization record '{sync_id}'")
        return json.loads(path.read_text(encoding="utf-8"))

    def list_records(self):
        if not self.items_dir.is_dir():
            return []
        records = []
        for path in sorted(self.items_dir.glob("*.json")):
            records.append(json.loads(path.read_text(encoding="utf-8")))
        return records

    def find_by_execution_receipt(self, execution_receipt_id):
        for record in self.list_records():
            receipt = record["receipt"]
            if receipt.get("source_kind") == "execution_receipt" and receipt.get("execution_receipt_id") == execution_receipt_id:
                return record
        return None

    def supersede_pending_intents(self, repository, target_number, new_sync_id):
        """Coalesce older unattempted/offline progress_intent entries without touching reconciling or execution_receipt items."""
        superseded = []
        for record in self.list_records():
            receipt = record["receipt"]
            if record.get("superseded_by") is not None:
                continue
            if receipt.get("source_kind") != "progress_intent":
                continue
            target = receipt["intended_target"]
            if target["repository"] != repository or target["target_number"] != target_number:
                continue
            if receipt["sync_status"] not in {"pending_sync", "unavailable_offline"}:
                continue
            if receipt["sync_id"] == new_sync_id:
                continue
            record["superseded_by"] = new_sync_id
            self.put_record(record)
            superseded.append(receipt["sync_id"])
        return superseded

    def put_proposal(self, record):
        copy_rec = copy.deepcopy(record)
        proposal = validate_knowledge_proposal(copy_rec["proposal"])
        proposal_id = proposal["proposal_id"]
        atomic_write_json(self.proposals_dir / f"{proposal_id}.json", copy_rec)
        return copy_rec

    def get_proposal(self, proposal_id):
        path = self.proposals_dir / f"{proposal_id}.json"
        if not path.is_file():
            raise KeyError(f"Unknown knowledge proposal '{proposal_id}'")
        return json.loads(path.read_text(encoding="utf-8"))

    def list_proposals(self):
        if not self.proposals_dir.is_dir():
            return []
        return [json.loads(p.read_text(encoding="utf-8")) for p in sorted(self.proposals_dir.glob("*.json"))]
