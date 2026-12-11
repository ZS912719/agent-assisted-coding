"""Crash-tolerant atomic JSON queue persistence for sync-coordinator."""

import copy
import json
import os
import re
import shutil
import uuid
from pathlib import Path
import tempfile

from agent_knowledge_contracts import (
    validate_knowledge_proposal,
    validate_synchronization_receipt,
)

BACKOFF_SCHEDULE_SECONDS = (30, 60, 120, 300, 600)
DEFAULT_MAX_ATTEMPTS = 10


def item_path(directory, identifier):
    if not isinstance(identifier, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}", identifier):
        raise ValueError("Invalid local state identifier")
    if os.name == "nt" and ":" in identifier:
        raise ValueError("Local state identifier cannot select a Windows alternate data stream")
    return directory / f"{identifier}.json"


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
        self.requested_sync_dir = Path(sync_dir).absolute()
        self.sync_dir = Path(sync_dir).resolve()
        self.items_dir = self.sync_dir / "items"
        self.proposals_dir = self.sync_dir / "proposals"
        self.sequence_file = self.sync_dir / "sequence.json"

    def validate_existing(self):
        """Validate every stored v1 item before a CLI command can alter state."""
        if self.requested_sync_dir.is_symlink():
            raise ValueError("Queue directory must not be a symbolic link")
        if self.sync_dir.exists():
            if not self.sync_dir.is_dir():
                raise ValueError("Queue directory must be a directory")
            if any(path.name not in {"items", "proposals", "sequence.json"} for path in self.sync_dir.iterdir()):
                raise ValueError("Unknown content in queue directory; inspect it without rewriting")
            for path in self.sync_dir.rglob("*"):
                if path.is_symlink():
                    raise ValueError("Queue entries must not be symbolic links")
            if self.items_dir.exists() and not self.items_dir.is_dir():
                raise ValueError("Queue items path must be a directory")
            if self.proposals_dir.exists() and not self.proposals_dir.is_dir():
                raise ValueError("Queue proposals path must be a directory")
            if self.sequence_file.exists() and not self.sequence_file.is_file():
                raise ValueError("Queue sequence path must be a file")
            for subdir in (self.items_dir, self.proposals_dir):
                if subdir.is_dir():
                    for entry in subdir.iterdir():
                        if entry.is_symlink() or not entry.is_file() or entry.suffix != ".json":
                            raise ValueError("Unknown content in queue directory; inspect it without rewriting")
        for record in self.list_records():
            validate_synchronization_receipt(record["receipt"])
            if not isinstance(record.get("payload"), dict):
                raise ValueError("Synchronization record is missing its payload")
        for record in self.list_proposals():
            validate_knowledge_proposal(record["proposal"])
        if self.sequence_file.exists():
            data = json.loads(self.sequence_file.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                raise ValueError("Invalid queue sequence file")
            value = data.get("last_sequence")
            if type(value) is not int or value < 0:
                raise ValueError("Invalid queue sequence file")

    def backup_before_write(self):
        """Preserve an existing queue byte-for-byte; never migrate or replay on read."""
        self.validate_existing()
        if not self.sync_dir.exists() or not any(self.sync_dir.iterdir()):
            return None
        backup_root = self.sync_dir.parent / (self.sync_dir.name + ".backups")
        if backup_root.is_symlink():
            raise ValueError("Backup directory must not be a symbolic link")
        backup_root.mkdir(exist_ok=True)
        destination = backup_root / uuid.uuid4().hex
        shutil.copytree(self.sync_dir, destination)
        return destination

    @staticmethod
    def _is_valid_seq(value):
        return isinstance(value, int) and not isinstance(value, bool) and value > 0

    def next_sequence(self):
        """Allocate and persist a strictly monotonic positive sequence number."""
        last_seq = 0
        if self.sequence_file.is_file():
            data = json.loads(self.sequence_file.read_text(encoding="utf-8"))
            candidate = data.get("last_sequence")
            if self._is_valid_seq(candidate):
                last_seq = candidate
        if self.items_dir.is_dir():
            for path in self.items_dir.glob("*.json"):
                item = json.loads(path.read_text(encoding="utf-8"))
                seq = item.get("sequence")
                if self._is_valid_seq(seq) and seq > last_seq:
                    last_seq = seq
        next_val = last_seq + 1
        atomic_write_json(self.sequence_file, {"last_sequence": next_val})
        return next_val

    def put_record(self, record):
        copy_rec = copy.deepcopy(record)
        receipt = validate_synchronization_receipt(copy_rec["receipt"])
        sync_id = receipt["sync_id"]
        target_path = item_path(self.items_dir, sync_id)
        if not self._is_valid_seq(copy_rec.get("sequence")):
            if target_path.is_file():
                existing = json.loads(target_path.read_text(encoding="utf-8"))
                if self._is_valid_seq(existing.get("sequence")):
                    copy_rec["sequence"] = existing["sequence"]
            if not self._is_valid_seq(copy_rec.get("sequence")):
                copy_rec["sequence"] = self.next_sequence()
        atomic_write_json(target_path, copy_rec)
        return copy_rec

    def get_record(self, sync_id):
        path = item_path(self.items_dir, sync_id)
        if not path.is_file():
            raise KeyError(f"Unknown synchronization record '{sync_id}'")
        record = json.loads(path.read_text(encoding="utf-8"))
        receipt = validate_synchronization_receipt(record["receipt"])
        if receipt["sync_id"] != sync_id:
            raise ValueError("Synchronization record filename and identity differ")
        return record

    def list_records(self):
        if not self.items_dir.is_dir():
            return []
        records = []
        for path in self.items_dir.glob("*.json"):
            records.append(self.get_record(path.stem))
        records.sort(
            key=lambda r: (
                r["sequence"] if self._is_valid_seq(r.get("sequence")) else 0,
                r.get("created_at", ""),
                r["receipt"]["sync_id"],
            )
        )
        return records

    def find_by_execution_receipt(self, execution_receipt_id):
        for record in self.list_records():
            receipt = record["receipt"]
            if receipt.get("source_kind") == "execution_receipt" and receipt.get("execution_receipt_id") == execution_receipt_id:
                return record
        return None

    def supersede_pending_intents(self, repository, target_number, new_sync_id):
        """Coalesce older unattempted/offline progress_intent entries without touching reconciling or execution_receipt items."""
        new_seq = None
        new_path = item_path(self.items_dir, new_sync_id)
        if new_path.is_file():
            candidate = json.loads(new_path.read_text(encoding="utf-8")).get("sequence")
            if self._is_valid_seq(candidate):
                new_seq = candidate
        superseded = []
        for record in self.list_records():
            receipt = record["receipt"]
            if record.get("superseded_by") is not None:
                continue
            if receipt.get("source_kind") != "progress_intent":
                continue
            target = receipt["intended_target"]
            if target["repository"].lower() != repository.lower() or target["target_number"] != target_number:
                continue
            if receipt["sync_status"] not in {"pending_sync", "unavailable_offline"}:
                continue
            if receipt["sync_id"] == new_sync_id:
                continue
            rec_seq = record.get("sequence")
            if new_seq is not None and self._is_valid_seq(rec_seq) and rec_seq >= new_seq:
                continue
            record["superseded_by"] = new_sync_id
            self.put_record(record)
            superseded.append(receipt["sync_id"])
        return superseded

    def put_proposal(self, record):
        copy_rec = copy.deepcopy(record)
        proposal = validate_knowledge_proposal(copy_rec["proposal"])
        proposal_id = proposal["proposal_id"]
        atomic_write_json(item_path(self.proposals_dir, proposal_id), copy_rec)
        return copy_rec

    def get_proposal(self, proposal_id):
        path = item_path(self.proposals_dir, proposal_id)
        if not path.is_file():
            raise KeyError(f"Unknown knowledge proposal '{proposal_id}'")
        record = json.loads(path.read_text(encoding="utf-8"))
        if validate_knowledge_proposal(record["proposal"])["proposal_id"] != proposal_id:
            raise ValueError("Knowledge proposal filename and identity differ")
        return record

    def list_proposals(self):
        if not self.proposals_dir.is_dir():
            return []
        return [self.get_proposal(p.stem) for p in sorted(self.proposals_dir.glob("*.json"))]
