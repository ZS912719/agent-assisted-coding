"""Immutable local v1 execution-request and execution-receipt persistence & handoff."""

import copy
from pathlib import Path

from agent_knowledge_contracts.contracts import (
    validate_execution_receipt,
    validate_execution_request,
)
from agent_knowledge_contracts.digest import canonical_json

from .coordinator import write_json
from .errors import Conflict, KnowledgeError
from .locking import serialized


class ReceiptStore:
    """Persist v1 execution requests/receipts in SQLite and optional read-only handoff files."""

    def __init__(self, store, handoff_dir=None):
        self.store = store
        self.handoff_dir = Path(handoff_dir).resolve() if handoff_dir is not None else None

    @serialized
    def record_request(self, request):
        validated = validate_execution_request(copy.deepcopy(request))
        request_id = validated["request_id"]
        try:
            existing = self.store.get("execution_request", request_id)
        except KnowledgeError:
            return self.store.put("execution_request", request_id, validated)
        existing_payload = {k: v for k, v in existing.items() if k != "version"}
        if canonical_json(existing_payload) != canonical_json(validated):
            raise Conflict(f"Execution request '{request_id}' reused with different content")
        return existing

    def get_request(self, request_id):
        return self.store.get("execution_request", request_id)

    def get_receipt(self, receipt_id):
        return self.store.get("execution_receipt", receipt_id)

    def get_reconciliation(self, receipt_id):
        try:
            return self.store.get("reconciliation_record", receipt_id)
        except KnowledgeError:
            return None

    def list_receipts(self, status=None, unresolved_only=False):
        receipts = self.store.list("execution_receipt")
        results = []
        for receipt in receipts:
            if status is not None and receipt["status"] != status:
                continue
            if unresolved_only:
                if not receipt["requires_human_reconciliation"]:
                    continue
                if self.get_reconciliation(receipt["receipt_id"]) is not None:
                    continue
            results.append(receipt)
        return results

    def unresolved_uncertain_for(self, request_id, repository, issue_number):
        """Return any unresolved receipt requiring human reconciliation for the same request or issue."""
        matches = []
        for receipt in self.list_receipts(unresolved_only=True):
            task = receipt["task_ref"]
            if receipt["request_id"] == request_id or (
                task["repository"] == repository and task["issue_number"] == issue_number
            ):
                matches.append(receipt)
        return matches

    def has_receipt_for_request(self, request_id):
        return any(item["request_id"] == request_id for item in self.store.list("execution_receipt"))

    @serialized
    def record_receipt(self, receipt):
        validated = validate_execution_receipt(copy.deepcopy(receipt))
        receipt_id = validated["receipt_id"]
        stored = self.store.put("execution_receipt", receipt_id, validated)
        if self.handoff_dir is not None:
            self.handoff_dir.mkdir(parents=True, exist_ok=True)
            write_json(self.handoff_dir / f"{receipt_id}.json", validated)
        return stored

    def export_handoff(self, destination_dir):
        """Write immutable v1 execution-receipt JSON files for read-only sync-coordinator consumption."""
        target = Path(destination_dir).resolve()
        target.mkdir(parents=True, exist_ok=True)
        index = []
        for receipt in self.store.list("execution_receipt"):
            payload = {k: v for k, v in receipt.items() if k != "version"}
            validate_execution_receipt(payload)
            filename = f"{payload['receipt_id']}.json"
            write_json(target / filename, payload)
            index.append(
                {
                    "receipt_id": payload["receipt_id"],
                    "request_id": payload["request_id"],
                    "status": payload["status"],
                    "requires_human_reconciliation": payload["requires_human_reconciliation"],
                    "finished_at": payload["finished_at"],
                    "file": filename,
                }
            )
        manifest = {"schema_version": "1.0", "receipts": index}
        write_json(target / "index.json", manifest)
        return {"directory": str(target), "count": len(index), "receipts": index}
