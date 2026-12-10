"""Tests for cross-device dedicated knowledge branch workflow (#13)."""

import base64
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
for rel in ("packages/shared-contracts", "packages/github-collaboration", "packages/sync-coordinator"):
    p = str(ROOT / rel)
    if p not in sys.path:
        sys.path.insert(0, p)

from agent_knowledge_contracts import ContractValidationError, validate_knowledge_proposal, validate_knowledge_reference
from agent_knowledge_github import CollaborationTools, GitHubError, verify_proposal_against_remote
from agent_knowledge_sync import SyncCoordinator, SyncQueueStore


def _b64(text):
    return base64.b64encode(text.encode("utf-8")).decode("ascii")


def _sha256(text):
    return "sha256:" + hashlib.sha256(text.encode("utf-8")).hexdigest()


class KnowledgeBranchAPI:
    def __init__(self, repo="owner/repo", branch="team-knowledge-vault"):
        self.repo = repo
        self.branch = branch
        self.commit_v1 = "1" * 40
        self.commit_v2 = "2" * 40
        self.branches = {branch: self.commit_v1}
        self.mode = "online"  # online | branch_missing | access_denied | offline | rate_limited
        self.requests = []
        self.blob_failures = {}
        self.blob_overrides = {}
        self.files = {
            self.commit_v1: {
                "Context-Index.md": "# Team Context\n- [Architecture](topics/Architecture.md)\n- [Workflow](topics/Workflow.md)\n",
                "topics/Architecture.md": "# Architecture\nTwo isolated plugins.\n",
                "topics/Workflow.md": "# Workflow\nGitHub Issues + PRs + Knowledge Branch.\n",
            },
            self.commit_v2: {
                "Context-Index.md": "# Team Context\n- [Architecture](topics/Architecture.md)\n",
                "topics/Architecture.md": "# Architecture\nUpdated v2.\n",
            },
        }

    def request(self, method, path, data=None):
        self.requests.append((method, path))
        if self.mode == "offline":
            raise GitHubError("GitHub request failed; remote service unavailable", code="unavailable_offline")
        if self.mode == "rate_limited":
            raise GitHubError("GitHub HTTP 429 rate limit exceeded; retry later", code="rate_limited", status_code=429)
        if self.mode == "access_denied":
            raise GitHubError("GitHub HTTP 403 permission denied", code="auth_or_permission_denied", status_code=403)
        if method != "GET":
            raise AssertionError("Knowledge retrieval tests must not mutate remote state")

        if f"/commits/{self.branch}" in path:
            if self.mode == "branch_missing" or self.branch not in self.branches:
                raise GitHubError("GitHub HTTP 404 resource or branch not found", code="not_found", status_code=404)
            return {"sha": self.branches[self.branch]}
        if "/commits/" in path:
            raise GitHubError("GitHub HTTP 404 resource or branch not found", code="not_found", status_code=404)
        if "/git/trees/" in path:
            commit = path.split("/git/trees/", 1)[1].split("?", 1)[0]
            tree = []
            for rel in sorted(self.files[commit]):
                tree.append({"path": rel, "type": "blob", "mode": "100644", "sha": f"{commit}:{rel}"})
            return {"truncated": False, "tree": tree}
        if "/git/blobs/" in path:
            blob_id = path.split("/git/blobs/", 1)[1]
            commit, rel = blob_id.split(":", 1)
            if rel in self.blob_failures:
                raise self.blob_failures[rel]
            if rel in self.blob_overrides:
                return self.blob_overrides[rel]
            return {"encoding": "base64", "content": _b64(self.files[commit][rel])}
        raise AssertionError(f"Unexpected GET: {path}")


class KnowledgeBranchTests(unittest.TestCase):
    def test_process_free_commit_pinned_retrieval_and_two_device_parity(self):
        api = KnowledgeBranchAPI()
        orig_popen = subprocess.Popen
        orig_run = subprocess.run
        orig_system = os.system

        def deny(*args, **kwargs):
            raise AssertionError("Local Git/process calls forbidden during knowledge branch retrieval")

        subprocess.Popen = deny
        subprocess.run = deny
        os.system = deny
        try:
            # Device A & Device B are completely independent CollaborationTools instances without local checkout/SQLite
            dev_a = CollaborationTools("owner/repo", api=api)
            dev_b = CollaborationTools("owner/repo", api=api)

            ref_a = dev_a.get_knowledge_reference(
                "team-knowledge-vault",
                linked_task={"issue_number": 13, "pr_number": 21, "source_commit": "a" * 40},
            )
            ref_b = dev_b.get_knowledge_reference(
                "team-knowledge-vault",
                pinned_commit=ref_a["knowledge_commit"],
                linked_task={"issue_number": 13, "pr_number": 21, "source_commit": "a" * 40},
            )
            validate_knowledge_reference(ref_a)
            validate_knowledge_reference(ref_b)
            self.assertEqual(ref_a["availability_status"], "resolved")
            self.assertEqual(ref_a["knowledge_commit"], api.commit_v1)
            self.assertEqual(ref_a["documents"], ref_b["documents"])

            arch_entry = next(d for d in ref_b["documents"] if d["path"] == "topics/Architecture.md")
            doc_b = dev_b.read_knowledge_document(ref_b["knowledge_commit"], arch_entry["path"], expected_sha256=arch_entry["sha256"])
            self.assertIn("Two isolated plugins.", doc_b["content"])

            # Digest mismatch detected explicitly
            with self.assertRaisesRegex(ValueError, "Digest mismatch"):
                dev_b.read_knowledge_document(ref_b["knowledge_commit"], arch_entry["path"], expected_sha256="sha256:" + "0" * 64)
        finally:
            subprocess.Popen = orig_popen
            subprocess.run = orig_run
            os.system = orig_system

    def test_failure_modes_surface_explicitly_without_fabricating_resolved_packet(self):
        api = KnowledgeBranchAPI()
        tools = CollaborationTools("owner/repo", api=api)

        for mode, expected_status in (
            ("branch_missing", "branch_missing"),
            ("access_denied", "access_denied"),
            ("offline", "unavailable_offline"),
        ):
            api.mode = mode
            res = tools.get_knowledge_reference("team-knowledge-vault")
            validate_knowledge_reference(res)
            self.assertEqual(res["availability_status"], expected_status)
            self.assertIsNone(res["knowledge_commit"])
            self.assertIsNone(res["documents"])
            self.assertTrue(res["diagnostic_code"])

        # Stale pinned reference detected when branch moves to v2
        api.mode = "online"
        api.branches["team-knowledge-vault"] = api.commit_v2
        stale = tools.get_knowledge_reference("team-knowledge-vault", pinned_commit=api.commit_v1)
        validate_knowledge_reference(stale)
        self.assertEqual(stale["availability_status"], "stale_reference")
        self.assertEqual(stale["knowledge_commit"], api.commit_v1)
        self.assertEqual(stale["diagnostic_code"], "knowledge_branch_advanced")

    def test_knowledge_proposal_review_gate_and_offline_sync_queue(self):
        api = KnowledgeBranchAPI()
        proposal = {
            "contract_type": "knowledge-proposal",
            "contract_version": "1.0",
            "proposal_id": "kp-20261207-13",
            "repository": "owner/repo",
            "knowledge_branch": "team-knowledge-vault",
            "initial_branch_proposal": False,
            "base_knowledge_commit": api.commit_v1,
            "linked_task": {"issue_number": 13, "pr_number": 21, "source_commit": "a" * 40},
            "proposer": {"worker_id": "local-author-1", "device_id": "device-a"},
            "documents": [
                {
                    "path": "topics/Knowledge-Branch.md",
                    "operation": "add",
                    "sha256": _sha256("# Knowledge Branch\n"),
                    "byte_length": 19,
                }
            ],
            "evidence_refs": ["commit:" + "a" * 40, "test:test_knowledge_branch"],
            "summary": "Propose approved knowledge branch topic without auto-publishing.",
            "requires_human_approval": True,
            "created_at": "2026-12-07T20:15:00Z",
        }
        validate_knowledge_proposal(proposal)

        # Reject silent draft promotion (requires_human_approval=False) or private SQLite paths
        no_approval = dict(proposal, requires_human_approval=False)
        with self.assertRaises(ContractValidationError):
            validate_knowledge_proposal(no_approval)

        bad_sqlite = dict(proposal, documents=[{"path": ".local/state.sqlite-wal", "operation": "add", "sha256": _sha256("x"), "byte_length": 1}])
        with self.assertRaises(ContractValidationError):
            validate_knowledge_proposal(bad_sqlite)

        # Queue offline during outage, then check after reconnect
        with tempfile.TemporaryDirectory() as tmp:
            store = SyncQueueStore(Path(tmp) / "sync")
            coord = SyncCoordinator(store, CollaborationTools("owner/repo", api=api))
            coord.enqueue_knowledge_proposal(proposal)

            api.mode = "offline"
            offline_res = coord.check_knowledge_proposals()
            self.assertEqual(offline_res[0]["status"], "unavailable_offline")

            # Reconnect with matching base commit -> ready_for_human_review (never auto-merged)
            api.mode = "online"
            ready_res = coord.check_knowledge_proposals()
            self.assertEqual(ready_res[0]["status"], "ready_for_human_review")
            self.assertTrue(ready_res[0]["requires_human_approval"])

            # Branch advances concurrently -> conflict_stale_revision, no overwrite/force-push
            api.branches["team-knowledge-vault"] = api.commit_v2
            conflict_res = coord.check_knowledge_proposals()
            self.assertEqual(conflict_res[0]["status"], "conflict_stale_revision")
            self.assertTrue(conflict_res[0]["requires_human_action"])

    def test_missing_indexed_document_surfaces_stale_reference_instead_of_resolved(self):
        api = KnowledgeBranchAPI()
        del api.files[api.commit_v1]["topics/Workflow.md"]
        tools = CollaborationTools("owner/repo", api=api)

        res = tools.get_knowledge_reference("team-knowledge-vault")
        validate_knowledge_reference(res)
        self.assertEqual(res["availability_status"], "stale_reference")
        self.assertEqual(res["knowledge_commit"], api.commit_v1)
        self.assertEqual(res["context_index_path"], "Context-Index.md")
        self.assertIsNone(res["documents"])
        self.assertEqual(res["diagnostic_code"], "missing_indexed_document")

    def test_rate_limited_distinguished_from_offline_diagnostic(self):
        api = KnowledgeBranchAPI()
        tools = CollaborationTools("owner/repo", api=api)
        linked = {"issue_number": 21, "pr_number": None, "source_commit": "b" * 40}

        api.mode = "offline"
        offline_res = tools.get_knowledge_reference("team-knowledge-vault", linked_task=linked)
        validate_knowledge_reference(offline_res)
        self.assertEqual(offline_res["availability_status"], "unavailable_offline")
        self.assertEqual(offline_res["diagnostic_code"], "github_unavailable_offline")
        self.assertIsNone(offline_res["knowledge_commit"])
        self.assertIsNone(offline_res["context_index_path"])
        self.assertIsNone(offline_res["documents"])
        self.assertEqual(offline_res["linked_task"], linked)

        api.mode = "rate_limited"
        rate_res = tools.get_knowledge_reference("team-knowledge-vault", linked_task=linked)
        validate_knowledge_reference(rate_res)
        self.assertEqual(rate_res["availability_status"], "unavailable_offline")
        self.assertEqual(rate_res["diagnostic_code"], "github_rate_limited")
        self.assertIsNone(rate_res["knowledge_commit"])
        self.assertIsNone(rate_res["context_index_path"])
        self.assertIsNone(rate_res["documents"])
        self.assertEqual(rate_res["linked_task"], linked)

    def test_index_blob_download_failures_return_structured_availability(self):
        linked = {"issue_number": 21, "pr_number": None, "source_commit": "c" * 40}
        cases = (
            (
                GitHubError("GitHub request failed; remote service unavailable", code="unavailable_offline"),
                "unavailable_offline",
                "github_unavailable_offline",
            ),
            (
                GitHubError("GitHub HTTP 429 rate limit exceeded; retry later", code="rate_limited", status_code=429),
                "unavailable_offline",
                "github_rate_limited",
            ),
            (
                GitHubError("GitHub HTTP 403 permission denied", code="auth_or_permission_denied", status_code=403),
                "access_denied",
                "github_access_denied",
            ),
        )
        for pinned in (None, "1" * 40):
            for error, expected_status, expected_diag in cases:
                with self.subTest(pinned=pinned, code=error.code):
                    api = KnowledgeBranchAPI()
                    api.blob_failures["Context-Index.md"] = error
                    tools = CollaborationTools("owner/repo", api=api)

                    res = tools.get_knowledge_reference(
                        "team-knowledge-vault",
                        pinned_commit=pinned,
                        linked_task=linked,
                    )
                    validate_knowledge_reference(res)
                    self.assertEqual(res["availability_status"], expected_status)
                    self.assertEqual(res["diagnostic_code"], expected_diag)
                    self.assertIsNone(res["knowledge_commit"])
                    self.assertIsNone(res["context_index_path"])
                    self.assertIsNone(res["documents"])
                    self.assertEqual(res["linked_task"], linked)
                    paths = [path for _, path in api.requests]
                    self.assertTrue(any("/commits/team-knowledge-vault" in p for p in paths))
                    self.assertTrue(any("/git/trees/" in p for p in paths))
                    self.assertTrue(any(p.endswith(f"/git/blobs/{api.commit_v1}:Context-Index.md") for p in paths))

    def test_subsequent_document_blob_failures_discard_partial_retrieval(self):
        linked = {"issue_number": 21, "pr_number": None, "source_commit": "d" * 40}
        cases = (
            (
                GitHubError("GitHub request failed; remote service unavailable", code="unavailable_offline"),
                "unavailable_offline",
                "github_unavailable_offline",
            ),
            (
                GitHubError("GitHub HTTP 429 rate limit exceeded; retry later", code="rate_limited", status_code=429),
                "unavailable_offline",
                "github_rate_limited",
            ),
            (
                GitHubError("GitHub HTTP 403 permission denied", code="auth_or_permission_denied", status_code=403),
                "access_denied",
                "github_access_denied",
            ),
        )
        for error, expected_status, expected_diag in cases:
            with self.subTest(code=error.code):
                api = KnowledgeBranchAPI()
                api.blob_failures["topics/Workflow.md"] = error
                tools = CollaborationTools("owner/repo", api=api)

                res = tools.get_knowledge_reference("team-knowledge-vault", linked_task=linked)
                validate_knowledge_reference(res)
                self.assertEqual(res["availability_status"], expected_status)
                self.assertEqual(res["diagnostic_code"], expected_diag)
                self.assertIsNone(res["knowledge_commit"])
                self.assertIsNone(res["context_index_path"])
                self.assertIsNone(res["documents"])
                self.assertEqual(res["linked_task"], linked)

                blob_paths = [path for _, path in api.requests if "/git/blobs/" in path]
                self.assertEqual(
                    blob_paths,
                    [
                        f"/repos/owner/repo/git/blobs/{api.commit_v1}:Context-Index.md",
                        f"/repos/owner/repo/git/blobs/{api.commit_v1}:topics/Architecture.md",
                        f"/repos/owner/repo/git/blobs/{api.commit_v1}:topics/Workflow.md",
                    ],
                )

    def test_blob_untranslated_github_errors_and_malformed_content_still_raise(self):
        for target_path in ("Context-Index.md", "topics/Workflow.md"):
            for err_code, status_code in (("not_found", 404), ("http_error", 422)):
                with self.subTest(stage=target_path, github_code=err_code):
                    api = KnowledgeBranchAPI()
                    api.blob_failures[target_path] = GitHubError(
                        f"Injected {err_code}",
                        code=err_code,
                        status_code=status_code,
                    )
                    tools = CollaborationTools("owner/repo", api=api)
                    with self.assertRaises(GitHubError) as ctx:
                        tools.get_knowledge_reference("team-knowledge-vault")
                    self.assertEqual(ctx.exception.code, err_code)

            malformed_payloads = (
                ("unsupported_encoding", {"encoding": "utf-8", "content": "plain"}),
                ("invalid_base64", {"encoding": "base64", "content": "!!!not-base64!!!"}),
                ("invalid_utf8", {"encoding": "base64", "content": base64.b64encode(b"\xff\xfe\xfd").decode("ascii")}),
                ("nul_byte", {"encoding": "base64", "content": _b64("hello\x00world")}),
            )
            for case_name, payload in malformed_payloads:
                with self.subTest(stage=target_path, malformed=case_name):
                    api = KnowledgeBranchAPI()
                    api.blob_overrides[target_path] = payload
                    tools = CollaborationTools("owner/repo", api=api)
                    with self.assertRaises(ValueError) as ctx:
                        tools.get_knowledge_reference("team-knowledge-vault")
                    self.assertNotIsInstance(ctx.exception, GitHubError)


if __name__ == "__main__":
    unittest.main()
