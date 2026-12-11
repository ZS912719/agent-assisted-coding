"""Internal progress publication and reconciliation services; no public tool dispatcher."""

from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile
from urllib.parse import urlencode

from agent_knowledge_contracts import INTENDED_STATES, canonical_digest

from .api import (
    GitHubAPI,
    GitHubError,
    issue_number,
    reject_secrets_and_paths,
    repository_name,
    text_field,
)
from .knowledge import (
    fetch_knowledge_reference,
    read_knowledge_document,
)

_MARKER_PREFIX = "<!-- agent-knowledge:progress:"
_SHA_MARKER_RE = re.compile(r"<!-- content-sha256:([0-9a-f]{64}) -->")
_OP_MARKER_RE = re.compile(r"<!-- operation-id:([A-Za-z0-9][A-Za-z0-9_.:-]{0,127}) -->")
_SAFE_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}$")


def task_view(item):
    return {
        key: item.get(key)
        for key in (
            "number",
            "title",
            "body",
            "state",
            "html_url",
            "updated_at",
            "assignees",
            "labels",
            "pull_request",
        )
    }


def _pr_view(item):
    base = item.get("base") if isinstance(item.get("base"), dict) else {}
    head = item.get("head") if isinstance(item.get("head"), dict) else {}
    base_repo = base.get("repo") if isinstance(base.get("repo"), dict) else {}
    head_repo = head.get("repo") if isinstance(head.get("repo"), dict) else {}
    return {
        "number": item.get("number"),
        "title": item.get("title"),
        "state": item.get("state"),
        "draft": item.get("draft"),
        "merged": item.get("merged"),
        "html_url": item.get("html_url"),
        "updated_at": item.get("updated_at"),
        "base": {
            "ref": base.get("ref"),
            "sha": base.get("sha"),
            "repo": {"full_name": base_repo.get("full_name")},
        },
        "head": {
            "ref": head.get("ref"),
            "sha": head.get("sha"),
            "repo": {"full_name": head_repo.get("full_name")},
        },
    }


def compute_task_digest(task_item):
    """Return a canonical sha256:<hex> digest binding Issue requirements (excluding noisy timestamps)."""
    core = {
        "number": task_item.get("number"),
        "title": task_item.get("title") or "",
        "body": task_item.get("body") or "",
        "state": task_item.get("state") or "",
    }
    return canonical_digest(core)


def parse_progress_comment(comment, repository, issue):
    """Extract structured progress metadata from an Issue comment."""
    body = comment.get("body") or ""
    marker = f"{_MARKER_PREFIX}{repository}:{issue} -->"
    if not body.startswith(marker + "\n"):
        return None
    sha_match = _SHA_MARKER_RE.search(body)
    op_match = _OP_MARKER_RE.search(body)
    user = comment.get("user") if isinstance(comment.get("user"), dict) else {}
    return {
        "comment_id": comment.get("id"),
        "html_url": comment.get("html_url"),
        "updated_at": comment.get("updated_at"),
        "author_login": user.get("login"),
        "content_sha256": f"sha256:{sha_match.group(1)}" if sha_match else None,
        "content_digest_hex": sha_match.group(1) if sha_match else None,
        "operation_id": op_match.group(1) if op_match else None,
        "body": body,
    }


def validate_progress_payload(issue, status, worker, device, summary, artifacts=None, operation_id=None):
    issue_number(issue)
    if status not in INTENDED_STATES:
        raise ValueError("Unsupported progress status")
    for value, name in ((worker, "worker"), (device, "device"), (summary, "summary")):
        text_field(value, name, 4000 if name == "summary" else 100)
        reject_secrets_and_paths(value, name)
    if operation_id is not None:
        if not isinstance(operation_id, str) or not _SAFE_ID_RE.fullmatch(operation_id):
            raise ValueError("Invalid operation_id")
        reject_secrets_and_paths(operation_id, "operation_id")
    normalized_artifacts = [] if artifacts is None else artifacts
    if not isinstance(normalized_artifacts, list) or len(normalized_artifacts) > 20:
        raise ValueError("Artifacts must be a list of at most 20 HTTPS URLs")
    for link in normalized_artifacts:
        if not isinstance(link, str) or not re.fullmatch(r"https://[^\s<>]+", link):
            raise ValueError("Artifacts must be HTTPS URLs")
    return normalized_artifacts


def progress_payload_digest(status, worker, device, summary, artifacts=None):
    payload = {
        "status": status,
        "worker": worker,
        "device": device,
        "summary": summary,
        "artifacts": [] if artifacts is None else artifacts,
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


class ProgressService:
    """Process-free GitHub Issue, PR, context, and shared-knowledge collaboration client."""

    def __init__(self, repository, api=None, allow_writes=False, receipts_dir=None):
        self.repository = repository_name(repository)
        self.api = api or GitHubAPI()
        self.allow_writes = bool(allow_writes)
        self.receipts_dir = Path(receipts_dir).resolve() if receipts_dir is not None else None
        self.root = f"/repos/{self.repository}"


    def get_task(self, issue):
        issue_number(issue)
        item = self.api.request("GET", f"{self.root}/issues/{issue}")
        if "pull_request" in item:
            raise ValueError("Expected an Issue, not a pull request")
        view = task_view(item)
        return {
            "repository": self.repository,
            "task": view,
            "task_digest": compute_task_digest(view),
            "comments": self.api.pages(f"{self.root}/issues/{issue}/comments"),
        }

    def get_pull_request(self, pr_number):
        issue_number(pr_number)
        pr = self.api.request("GET", f"{self.root}/pulls/{pr_number}")
        base_repo = ((pr or {}).get("base") or {}).get("repo") or {}
        full_name = base_repo.get("full_name")
        if isinstance(full_name, str) and full_name.lower() != self.repository.lower():
            raise ValueError("Pull request does not target the configured repository")
        return {
            "repository": self.repository,
            "pull_request": _pr_view(pr),
        }

    def related_work(self):
        items = self.api.pages(self.root + "/issues?state=open")
        return {
            "repository": self.repository,
            "items": [task_view(x) for x in items],
            "note": "All open Issues and PRs; semantic comparison requires inspection.",
        }


    def get_knowledge_reference(
        self,
        knowledge_branch,
        context_index_path="Context-Index.md",
        pinned_commit=None,
        linked_task=None,
        document_paths=None,
    ):
        return fetch_knowledge_reference(
            self.api,
            self.repository,
            knowledge_branch,
            context_index_path=context_index_path,
            pinned_commit=pinned_commit,
            linked_task=linked_task,
            document_paths=document_paths,
        )

    def read_knowledge_document(self, knowledge_commit, path, expected_sha256=None):
        return read_knowledge_document(
            self.api,
            self.repository,
            knowledge_commit,
            path,
            expected_sha256=expected_sha256,
        )

    def inspect_remote_progress(self, issue):
        """Read-only helper used by sync-coordinator to reconcile remote progress state."""
        task_packet = self.get_task(issue)
        login = (self.api.request("GET", "/user") or {}).get("login")
        if not isinstance(login, str) or not login:
            raise GitHubError("Unable to determine authenticated GitHub login", code="auth_or_permission_denied")
        comments = task_packet["comments"]
        own_comments = []
        for comment in comments:
            parsed = parse_progress_comment(comment, self.repository, issue)
            if parsed is not None and parsed["author_login"] == login:
                own_comments.append(parsed)
        return {
            "repository": self.repository,
            "issue": issue,
            "task_digest": task_packet["task_digest"],
            "authenticated_login": login,
            "own_progress_comments": own_comments,
        }

    def report_progress(self, issue, status, worker, device, summary, artifacts=None, operation_id=None):
        if not self.allow_writes:
            raise ValueError("Progress writes disabled; start with --allow-writes after explicit authorization")
        artifacts = validate_progress_payload(
            issue,
            status,
            worker,
            device,
            summary,
            artifacts=artifacts,
            operation_id=operation_id,
        )

        self.get_task(issue)
        login = (self.api.request("GET", "/user") or {}).get("login")
        marker = f"{_MARKER_PREFIX}{self.repository}:{issue} -->"
        comments = self.api.pages(f"{self.root}/issues/{issue}/comments")
        matches = [
            c
            for c in comments
            if c.get("body", "").startswith(marker + "\n") and c.get("user", {}).get("login") == login
        ]
        if len(matches) > 1:
            raise ValueError("Multiple progress summaries; reconcile remotely before updating")

        digest = progress_payload_digest(status, worker, device, summary, artifacts)
        stamp = f"<!-- content-sha256:{digest} -->"
        existing = parse_progress_comment(matches[0], self.repository, issue) if matches else None
        if existing is not None and existing["content_digest_hex"] == digest:
            remote_operation_id = existing["operation_id"]
            duplicate = operation_id is not None and operation_id != remote_operation_id
            return {
                "repository": self.repository,
                "issue": issue,
                "changed": False,
                "comment_id": matches[0].get("id"),
                "comment_url": matches[0].get("html_url"),
                "updated_at": matches[0].get("updated_at"),
                "digest": digest,
                "operation_id": remote_operation_id,
                "requested_operation_id": operation_id,
                "outcome": "rejected_duplicate" if duplicate else "unchanged",
            }

        header_lines = [marker, stamp]
        if operation_id is not None:
            header_lines.append(f"<!-- operation-id:{operation_id} -->")
        body = (
            "\n".join(header_lines)
            + f"\n## Task progress\n\nStatus: `{status}`\n\nWorker: {worker}\n\nDevice: {device}\n\n{summary}"
        )
        if artifacts:
            body += "\n\nArtifacts:\n" + "\n".join(f"- {link}" for link in artifacts)
        body += "\n\nUpdated: " + datetime.now(timezone.utc).isoformat()

        path = (
            f"{self.root}/issues/comments/{matches[0]['id']}"
            if matches
            else f"{self.root}/issues/{issue}/comments"
        )
        result = self.api.request("PATCH" if matches else "POST", path, {"body": body})
        receipt = {
            "repository": self.repository,
            "issue": issue,
            "digest": digest,
            "operation_id": operation_id,
            "comment_id": result.get("id"),
            "comment_url": result.get("html_url"),
            "updated_at": result.get("updated_at"),
            "changed": True,
        }
        if self.receipts_dir is not None:
            try:
                self.receipts_dir.mkdir(parents=True, exist_ok=True)
                name = self.repository.replace("/", "--") + f"-{issue}.json"
                target = self.receipts_dir / name
                descriptor, temporary = tempfile.mkstemp(prefix=".receipt-", dir=self.receipts_dir)
                try:
                    with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
                        handle.write(json.dumps(receipt, indent=2))
                        handle.flush()
                        os.fsync(handle.fileno())
                    os.replace(temporary, target)
                finally:
                    Path(temporary).unlink(missing_ok=True)
            except OSError:
                receipt["receipt_warning"] = "Remote write succeeded; local receipt could not be saved"
        return receipt
