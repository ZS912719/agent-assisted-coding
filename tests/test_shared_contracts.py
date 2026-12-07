"""Tests for shared-contracts dependency isolation, v1 contract validation, and stdio MCP framing."""

import ast
import copy
import io
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
CONTRACTS_SRC = ROOT / "packages" / "shared-contracts"
if str(CONTRACTS_SRC) not in sys.path:
    sys.path.insert(0, str(CONTRACTS_SRC))

from agent_knowledge_contracts import (
    ContractValidationError,
    canonical_digest,
    normalize_relative_path,
    serve_client,
    validate_execution_receipt,
    validate_execution_request,
    validate_knowledge_proposal,
    validate_knowledge_reference,
    validate_synchronization_receipt,
)

FORBIDDEN_MODULES = {
    "subprocess",
    "os",
    "pty",
    "multiprocessing",
    "ctypes",
    "signal",
    "sqlite3",
    "urllib",
    "http",
    "socket",
    "shutil",
    "pathlib",
    "agent_knowledge",
    "agent_knowledge_local",
}


def sample_knowledge_ref():
    return {
        "contract_type": "knowledge-reference",
        "contract_version": "1.0",
        "repository": "ZS912719/agent-knowledge-management",
        "knowledge_branch": "team-knowledge-vault",
        "knowledge_commit": "0" * 40,
        "context_index_path": "Context-Index.md",
        "retrieval_mode": "github_api_process_free",
        "documents": [
            {
                "path": "Context-Index.md",
                "sha256": "sha256:" + "1" * 64,
                "byte_length": 120,
            }
        ],
        "linked_task": {"issue_number": 10, "pr_number": None, "source_commit": "a" * 40},
        "availability_status": "resolved",
        "diagnostic_code": None,
    }


def sample_execution_request():
    return {
        "contract_type": "execution-request",
        "contract_version": "1.0",
        "request_id": "req-20261206-0001",
        "task_ref": {
            "repository": "ZS912719/agent-knowledge-management",
            "issue_number": 10,
            "issue_updated_at": "2026-12-06T12:00:00Z",
            "task_digest": "sha256:" + "a" * 64,
        },
        "accountable_github_user": "ZS912719",
        "executor": {"worker_id": "local-author-1", "device_id": "workstation-primary"},
        "workspace_boundary": {
            "workspace_scope": "repo-branch:feat/local-execution-plugin",
            "base_commit": "b" * 40,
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
        "authorized_at": "2026-12-06T12:05:00Z",
    }


def sample_execution_receipt():
    return {
        "contract_type": "execution-receipt",
        "contract_version": "1.0",
        "receipt_id": "exec-20261206-0001",
        "request_id": "req-20261206-0001",
        "task_ref": {
            "repository": "ZS912719/agent-knowledge-management",
            "issue_number": 10,
            "task_digest": "sha256:" + "a" * 64,
        },
        "executor": {"worker_id": "local-author-1", "device_id": "workstation-primary"},
        "status": "completed",
        "requires_human_reconciliation": False,
        "replay_permitted": False,
        "artifacts": [
            {
                "kind": "workspace_file",
                "ref": "src/app.py",
                "sha256": "sha256:" + "c" * 64,
                "byte_length": 42,
            }
        ],
        "knowledge_ref_used": None,
        "summary": "Completed scoped write inside src/.",
        "finished_at": "2026-12-06T12:10:00Z",
    }


class SharedContractsTests(unittest.TestCase):
    def test_shared_contracts_ast_has_zero_forbidden_imports(self):
        package_dir = CONTRACTS_SRC / "agent_knowledge_contracts"
        py_files = sorted(package_dir.glob("*.py"))
        self.assertGreater(len(py_files), 0)
        for path in py_files:
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        top = alias.name.split(".", 1)[0]
                        self.assertNotIn(top, FORBIDDEN_MODULES, f"{path.name} imports forbidden '{top}'")
                elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
                    top = node.module.split(".", 1)[0]
                    self.assertNotIn(top, FORBIDDEN_MODULES, f"{path.name} imports forbidden '{top}'")

    def test_valid_contracts_and_canonical_digest(self):
        req = sample_execution_request()
        req["knowledge_ref"] = sample_knowledge_ref()
        self.assertEqual(validate_execution_request(req)["request_id"], "req-20261206-0001")
        self.assertEqual(validate_execution_receipt(sample_execution_receipt())["status"], "completed")
        self.assertEqual(validate_knowledge_reference(sample_knowledge_ref())["availability_status"], "resolved")
        sync = {
            "contract_type": "synchronization-receipt",
            "contract_version": "1.0",
            "sync_id": "sync-0001",
            "source_kind": "execution_receipt",
            "execution_receipt_id": "exec-20261206-0001",
            "request_id": "req-20261206-0001",
            "operation_id": "op-1234",
            "intended_target": {
                "repository": "ZS912719/agent-knowledge-management",
                "target_kind": "issue_comment",
                "target_number": 10,
                "expected_task_digest": "sha256:" + "a" * 64,
                "expected_candidate_ref": "commit:" + "d" * 7,
            },
            "intended_state": "in_review",
            "payload_digest": canonical_digest({"summary": "ok"}),
            "sync_status": "confirmed_remote",
            "remote_evidence": {
                "observed_comment_id": 123,
                "observed_updated_at": "2026-12-06T12:12:00Z",
                "matched_fields": ["operation_id"],
            },
            "requires_human_action": False,
            "last_checked_at": "2026-12-06T12:12:01Z",
        }
        self.assertEqual(validate_synchronization_receipt(sync)["sync_status"], "confirmed_remote")

        intent_sync = {
            "contract_type": "synchronization-receipt",
            "contract_version": "1.0",
            "sync_id": "sync-0000",
            "source_kind": "progress_intent",
            "execution_receipt_id": None,
            "request_id": "req-20261206-0001",
            "operation_id": "op-intent-1",
            "intended_target": {
                "repository": "ZS912719/agent-knowledge-management",
                "target_kind": "issue_comment",
                "target_number": 10,
                "expected_task_digest": "sha256:" + "a" * 64,
                "expected_candidate_ref": None,
            },
            "intended_state": "in_progress",
            "payload_digest": canonical_digest({"summary": "starting"}),
            "sync_status": "pending_sync",
            "remote_evidence": None,
            "requires_human_action": False,
            "last_checked_at": "2026-12-06T12:05:01Z",
        }
        self.assertEqual(validate_synchronization_receipt(intent_sync)["source_kind"], "progress_intent")

        missing_ref = {
            "contract_type": "knowledge-reference",
            "contract_version": "1.0",
            "repository": "ZS912719/agent-knowledge-management",
            "knowledge_branch": "team-knowledge-vault",
            "knowledge_commit": None,
            "context_index_path": None,
            "retrieval_mode": "github_api_process_free",
            "documents": None,
            "linked_task": {"issue_number": 11, "pr_number": None, "source_commit": "a" * 40},
            "availability_status": "branch_missing",
            "diagnostic_code": "github_branch_not_found",
        }
        self.assertEqual(validate_knowledge_reference(missing_ref)["availability_status"], "branch_missing")

        stale_ref = {
            "contract_type": "knowledge-reference",
            "contract_version": "1.0",
            "repository": "ZS912719/agent-knowledge-management",
            "knowledge_branch": "team-knowledge-vault",
            "knowledge_commit": "0" * 40,
            "context_index_path": "Context-Index.md",
            "retrieval_mode": "github_api_process_free",
            "documents": None,
            "linked_task": None,
            "availability_status": "stale_reference",
            "diagnostic_code": "knowledge_branch_advanced",
        }
        self.assertEqual(validate_knowledge_reference(stale_ref)["availability_status"], "stale_reference")

        proposal = {
            "contract_type": "knowledge-proposal",
            "contract_version": "1.0",
            "proposal_id": "kp-20261207-01",
            "repository": "ZS912719/agent-knowledge-management",
            "knowledge_branch": "team-knowledge-vault",
            "initial_branch_proposal": False,
            "base_knowledge_commit": "1" * 40,
            "linked_task": {"issue_number": 13, "pr_number": 15, "source_commit": "2" * 40},
            "proposer": {"worker_id": "local-author-1", "device_id": "workstation-primary"},
            "documents": [
                {
                    "path": "topics/Knowledge-Branch.md",
                    "operation": "update",
                    "sha256": "sha256:" + "3" * 64,
                    "byte_length": 512,
                }
            ],
            "evidence_refs": ["commit:" + "2" * 40, "test:test_knowledge_branch"],
            "summary": "Document approved cross-device knowledge branch layout.",
            "requires_human_approval": True,
            "created_at": "2026-12-07T20:00:00Z",
        }
        self.assertTrue(validate_knowledge_proposal(proposal)["requires_human_approval"])

    def test_contract_validation_rejects_invariants_paths_and_secrets(self):
        with self.assertRaises(ContractValidationError):
            normalize_relative_path("../escape.py")
        with self.assertRaises(ContractValidationError):
            normalize_relative_path("C:\\secret\\file.py")

        bad_req = sample_execution_request()
        bad_req["workspace_boundary"]["allowed_paths"] = []
        with self.assertRaises(ContractValidationError):
            validate_execution_request(bad_req)

        bad_exec = sample_execution_request()
        bad_exec["executor"]["device_id"] = "C:\\Users\\alice"
        with self.assertRaises(ContractValidationError):
            validate_execution_request(bad_exec)

        bad_uncertain = copy.deepcopy(sample_execution_receipt())
        bad_uncertain["status"] = "uncertain_execution"
        bad_uncertain["requires_human_reconciliation"] = False
        with self.assertRaises(ContractValidationError):
            validate_execution_receipt(bad_uncertain)

        bad_replay = copy.deepcopy(sample_execution_receipt())
        bad_replay["replay_permitted"] = True
        with self.assertRaises(ContractValidationError):
            validate_execution_receipt(bad_replay)

        bad_secret = copy.deepcopy(sample_execution_receipt())
        bad_secret["summary"] = "Leaked ghp_1234567890abcdef123456 token"
        with self.assertRaises(ContractValidationError):
            validate_execution_receipt(bad_secret)

        bad_missing_ref = copy.deepcopy(sample_knowledge_ref())
        bad_missing_ref["availability_status"] = "branch_missing"
        with self.assertRaises(ContractValidationError):
            validate_knowledge_reference(bad_missing_ref)

        bad_intent = {
            "contract_type": "synchronization-receipt",
            "contract_version": "1.0",
            "sync_id": "sync-bad-intent",
            "source_kind": "progress_intent",
            "execution_receipt_id": None,
            "request_id": "req-1",
            "operation_id": "op-1",
            "intended_target": {
                "repository": "ZS912719/agent-knowledge-management",
                "target_kind": "issue_comment",
                "target_number": 10,
                "expected_task_digest": "sha256:" + "a" * 64,
                "expected_candidate_ref": None,
            },
            "intended_state": "done",
            "payload_digest": canonical_digest({"summary": "premature done"}),
            "sync_status": "pending_sync",
            "remote_evidence": None,
            "requires_human_action": False,
            "last_checked_at": "2026-12-06T12:05:01Z",
        }
        with self.assertRaises(ContractValidationError):
            validate_synchronization_receipt(bad_intent)

        bad_proposal = {
            "contract_type": "knowledge-proposal",
            "contract_version": "1.0",
            "proposal_id": "kp-bad",
            "repository": "ZS912719/agent-knowledge-management",
            "knowledge_branch": "team-knowledge-vault",
            "initial_branch_proposal": False,
            "base_knowledge_commit": "1" * 40,
            "linked_task": {"issue_number": 13, "pr_number": None, "source_commit": "2" * 40},
            "proposer": {"worker_id": "local-author-1", "device_id": "workstation-primary"},
            "documents": [
                {
                    "path": ".local/state.sqlite",
                    "operation": "add",
                    "sha256": "sha256:" + "3" * 64,
                    "byte_length": 100,
                }
            ],
            "evidence_refs": ["commit:" + "2" * 40],
            "summary": "Should reject sqlite path",
            "requires_human_approval": True,
            "created_at": "2026-12-07T20:00:00Z",
        }
        with self.assertRaises(ContractValidationError):
            validate_knowledge_proposal(bad_proposal)

    def test_serve_client_framing(self):
        class FakeClient:
            def schemas(self):
                return [{"name": "ping_tool", "description": "ok", "inputSchema": {"type": "object"}}]

            def call(self, name, arguments):
                return {"tool": name, "args": arguments}

        incoming = io.StringIO(
            "\n".join(
                [
                    json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize"}),
                    json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}),
                    json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/list"}),
                    json.dumps(
                        {
                            "jsonrpc": "2.0",
                            "id": 3,
                            "method": "tools/call",
                            "params": {"name": "ping_tool", "arguments": {"x": 1}},
                        }
                    ),
                ]
            )
            + "\n"
        )
        outgoing = io.StringIO()
        serve_client(FakeClient(), "test-instructions", incoming, outgoing, server_name="contracts-test")
        replies = [json.loads(line) for line in outgoing.getvalue().splitlines()]
        self.assertEqual(len(replies), 3)
        self.assertEqual(replies[0]["result"]["serverInfo"]["name"], "contracts-test")
        self.assertEqual(replies[1]["result"]["tools"][0]["name"], "ping_tool")
        self.assertEqual(json.loads(replies[2]["result"]["content"][0]["text"]), {"tool": "ping_tool", "args": {"x": 1}})


if __name__ == "__main__":
    unittest.main()
