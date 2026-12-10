"""Process-free GitHub API retrieval for versioned Markdown context and knowledge branches."""

import base64
import hashlib
import re
from urllib.parse import quote

from agent_knowledge_contracts import (
    normalize_relative_path,
    validate_knowledge_proposal,
    validate_knowledge_reference,
)

from .api import GitHubError, reject_secrets_and_paths, repository_name, text_field

_COMMIT_SHA_RE = re.compile(r"^[0-9a-f]{40}$")
_MD_LINK_RE = re.compile(r"\[[^\]]+\]\(([^)#\s]+)(?:#[^)]*)?\)")
_FORBIDDEN_KNOWLEDGE_SUFFIXES = (".sqlite", ".sqlite3", ".db", "-wal", "-shm", ".env")
_DEFAULT_CONTEXT_FILES = ("AGENTS.md", "docs/capabilities.md", "docs/github-first.md")
_MAX_TOTAL_BYTES = 200_000
_MAX_DOCUMENTS = 50


def _validate_ref(ref, name="ref"):
    text_field(ref, name, 200)
    if ref.startswith("-") or any(ch.isspace() for ch in ref) or ".." in ref:
        raise ValueError(f"Invalid {name}")
    reject_secrets_and_paths(ref, name)
    return ref


def _validate_commit_sha(commit, name="commit"):
    if not isinstance(commit, str) or not _COMMIT_SHA_RE.fullmatch(commit):
        raise ValueError(f"{name} must be a 40-char lowercase Git SHA")
    return commit


def _decode_blob_text(blob_payload, path):
    if not isinstance(blob_payload, dict) or blob_payload.get("encoding") != "base64":
        raise ValueError(f"Unsupported GitHub blob payload for '{path}'")
    raw_b64 = blob_payload.get("content", "")
    raw_bytes = base64.b64decode(raw_b64.encode("ascii"))
    try:
        text = raw_bytes.decode("utf-8")
    except UnicodeDecodeError as error:
        raise ValueError(f"Knowledge document '{path}' must be UTF-8 text") from error
    if "\x00" in text:
        raise ValueError(f"Knowledge document '{path}' must not contain NUL bytes")
    return raw_bytes, text


def _fetch_tree_index(api, repo, commit):
    tree = api.request("GET", f"/repos/{repo}/git/trees/{commit}?recursive=1")
    if not isinstance(tree, dict) or not isinstance(tree.get("tree"), list):
        raise GitHubError("Invalid Git tree payload from GitHub API", code="http_error")
    if tree.get("truncated"):
        raise ValueError("GitHub repository tree truncated; narrow knowledge scope before retrieval")
    entries = {}
    for entry in tree["tree"]:
        if entry.get("type") != "blob" or entry.get("mode") == "120000":
            continue
        raw_path = entry.get("path", "")
        rel = normalize_relative_path(raw_path)
        entries[rel] = entry
    return entries


def _fetch_blob(api, repo, blob_sha, path):
    blob = api.request("GET", f"/repos/{repo}/git/blobs/{blob_sha}")
    return _decode_blob_text(blob, path)


def fetch_repository_context(api, repository, ref=None):
    """Retrieve committed Markdown context via GitHub REST API without local Git."""
    repo = repository_name(repository)
    target_ref = ref
    if target_ref is None or target_ref == "HEAD":
        repo_meta = api.request("GET", f"/repos/{repo}")
        default_branch = (repo_meta or {}).get("default_branch")
        if not isinstance(default_branch, str) or not default_branch:
            raise ValueError("Unable to determine repository default branch from GitHub API")
        target_ref = default_branch
    _validate_ref(target_ref, "Git revision")

    commit_obj = api.request("GET", f"/repos/{repo}/commits/{quote(target_ref, safe='')}")
    commit = _validate_commit_sha((commit_obj or {}).get("sha"), "commit")
    tree_entries = _fetch_tree_index(api, repo, commit)

    decision_paths = tuple(
        sorted(p for p in tree_entries if p.startswith("docs/decisions/") and p.endswith(".md"))
    )
    requested_paths = _DEFAULT_CONTEXT_FILES + decision_paths
    files = {}
    total_chars = 0
    for path in requested_paths:
        entry = tree_entries.get(path)
        if entry is None:
            continue
        _, text = _fetch_blob(api, repo, entry["sha"], path)
        total_chars += len(text)
        if total_chars > _MAX_TOTAL_BYTES:
            raise ValueError("Shared context exceeds limit; narrow context before review")
        files[path] = text
    return {
        "repository": repo,
        "revision": commit,
        "retrieval_mode": "github_api_process_free",
        "files": files,
        "missing": [p for p in requested_paths if p not in tree_entries],
    }


def parse_context_index_paths(index_text):
    """Extract normalized relative Markdown document paths referenced from Context-Index.md."""
    paths = []
    seen = set()
    for match in _MD_LINK_RE.finditer(index_text or ""):
        target = match.group(1).strip()
        if not target or target.startswith(("http://", "https://", "mailto:", "#")):
            continue
        try:
            normalized = normalize_relative_path(target)
        except Exception:
            continue
        if normalized not in seen:
            seen.add(normalized)
            paths.append(normalized)
    return paths


def _unresolved_reference(repo, branch, status, diagnostic_code, linked_task=None,
                          pinned_commit=None, context_index_path=None):
    payload = {
        "contract_type": "knowledge-reference",
        "contract_version": "1.0",
        "repository": repo,
        "knowledge_branch": branch,
        "knowledge_commit": pinned_commit,
        "context_index_path": context_index_path,
        "retrieval_mode": "github_api_process_free",
        "documents": None,
        "linked_task": linked_task,
        "availability_status": status,
        "diagnostic_code": diagnostic_code,
    }
    return validate_knowledge_reference(payload)


def _translate_retrieval_error(error, repo, branch, linked_task=None, *, allow_not_found=False):
    if allow_not_found and error.code == "not_found":
        return _unresolved_reference(
            repo, branch, "branch_missing", "github_branch_not_found", linked_task=linked_task
        )
    if error.code == "auth_or_permission_denied":
        return _unresolved_reference(
            repo, branch, "access_denied", "github_access_denied", linked_task=linked_task
        )
    if error.code == "rate_limited":
        return _unresolved_reference(
            repo, branch, "unavailable_offline", "github_rate_limited", linked_task=linked_task
        )
    if error.code == "unavailable_offline":
        return _unresolved_reference(
            repo, branch, "unavailable_offline", "github_unavailable_offline", linked_task=linked_task
        )
    return None


def fetch_knowledge_reference(
    api,
    repository,
    knowledge_branch,
    context_index_path="Context-Index.md",
    pinned_commit=None,
    linked_task=None,
    document_paths=None,
):
    """Resolve an immutable knowledge-reference (1.0) packet via process-free GitHub API."""
    repo = repository_name(repository)
    branch = _validate_ref(knowledge_branch, "knowledge_branch")
    index_rel = normalize_relative_path(context_index_path)
    if pinned_commit is not None:
        _validate_commit_sha(pinned_commit, "pinned_commit")

    try:
        commit_obj = api.request("GET", f"/repos/{repo}/commits/{quote(branch, safe='')}")
    except GitHubError as error:
        translated = _translate_retrieval_error(
            error, repo, branch, linked_task=linked_task, allow_not_found=True
        )
        if translated is not None:
            return translated
        raise

    branch_commit = _validate_commit_sha((commit_obj or {}).get("sha"), "knowledge_commit")
    if pinned_commit is not None and pinned_commit != branch_commit:
        return _unresolved_reference(
            repo,
            branch,
            "stale_reference",
            "knowledge_branch_advanced",
            linked_task=linked_task,
            pinned_commit=pinned_commit,
            context_index_path=index_rel,
        )

    commit = pinned_commit or branch_commit
    try:
        tree_entries = _fetch_tree_index(api, repo, commit)
    except GitHubError as error:
        translated = _translate_retrieval_error(error, repo, branch, linked_task=linked_task)
        if translated is not None:
            return translated
        raise

    if index_rel not in tree_entries:
        raise ValueError(f"Configured context index '{index_rel}' not found in knowledge commit {commit}")

    try:
        index_bytes, index_text = _fetch_blob(api, repo, tree_entries[index_rel]["sha"], index_rel)
    except GitHubError as error:
        translated = _translate_retrieval_error(error, repo, branch, linked_task=linked_task)
        if translated is not None:
            return translated
        raise
    selected_paths = [index_rel]
    if document_paths is not None:
        if not isinstance(document_paths, list):
            raise ValueError("document_paths must be a list of relative paths")
        for raw in document_paths:
            rel = normalize_relative_path(raw)
            if rel not in tree_entries:
                raise ValueError(f"Requested knowledge document '{rel}' missing in commit {commit}")
            if rel not in selected_paths:
                selected_paths.append(rel)
    else:
        missing_indexed = []
        for rel in parse_context_index_paths(index_text):
            if rel not in tree_entries:
                missing_indexed.append(rel)
            elif rel not in selected_paths:
                selected_paths.append(rel)
        if missing_indexed:
            return _unresolved_reference(
                repo,
                branch,
                "stale_reference",
                "missing_indexed_document",
                linked_task=linked_task,
                pinned_commit=commit,
                context_index_path=index_rel,
            )

    if len(selected_paths) > _MAX_DOCUMENTS:
        raise ValueError("Knowledge packet exceeds document limit; pass explicit document_paths")

    documents = []
    total_bytes = 0
    for rel in selected_paths:
        parts = rel.split("/")
        if parts[0] in {".local", ".git"} or any(rel.lower().endswith(s) for s in _FORBIDDEN_KNOWLEDGE_SUFFIXES):
            raise ValueError(f"Forbidden private/runtime path in knowledge packet: '{rel}'")
        if rel == index_rel:
            raw_bytes = index_bytes
        else:
            try:
                raw_bytes, _ = _fetch_blob(api, repo, tree_entries[rel]["sha"], rel)
            except GitHubError as error:
                translated = _translate_retrieval_error(error, repo, branch, linked_task=linked_task)
                if translated is not None:
                    return translated
                raise
        total_bytes += len(raw_bytes)
        if total_bytes > _MAX_TOTAL_BYTES:
            raise ValueError("Knowledge packet exceeds 200 KB limit; narrow document_paths")
        documents.append(
            {
                "path": rel,
                "sha256": "sha256:" + hashlib.sha256(raw_bytes).hexdigest(),
                "byte_length": len(raw_bytes),
            }
        )

    payload = {
        "contract_type": "knowledge-reference",
        "contract_version": "1.0",
        "repository": repo,
        "knowledge_branch": branch,
        "knowledge_commit": commit,
        "context_index_path": index_rel,
        "retrieval_mode": "github_api_process_free",
        "documents": documents,
        "linked_task": linked_task,
        "availability_status": "resolved",
        "diagnostic_code": None,
    }
    return validate_knowledge_reference(payload)


def read_knowledge_document(api, repository, knowledge_commit, path, expected_sha256=None):
    """Read one UTF-8 knowledge document pinned to an immutable 40-char commit SHA."""
    repo = repository_name(repository)
    commit = _validate_commit_sha(knowledge_commit, "knowledge_commit")
    rel = normalize_relative_path(path)
    tree_entries = _fetch_tree_index(api, repo, commit)
    entry = tree_entries.get(rel)
    if entry is None:
        raise GitHubError(f"Knowledge document '{rel}' not found at commit {commit}", code="not_found", status_code=404)
    raw_bytes, text = _fetch_blob(api, repo, entry["sha"], rel)
    if len(raw_bytes) > _MAX_TOTAL_BYTES:
        raise ValueError("Knowledge document exceeds 200 KB limit")
    digest = "sha256:" + hashlib.sha256(raw_bytes).hexdigest()
    if expected_sha256 is not None and digest != expected_sha256:
        raise ValueError(f"Digest mismatch for '{rel}' at {commit}: expected {expected_sha256}, got {digest}")
    return {
        "repository": repo,
        "knowledge_commit": commit,
        "path": rel,
        "sha256": digest,
        "byte_length": len(raw_bytes),
        "content": text,
        "retrieval_mode": "github_api_process_free",
    }


def verify_proposal_against_remote(api, proposal):
    """Check whether a knowledge-proposal (1.0) cleanly matches the remote knowledge branch tip."""
    validated = validate_knowledge_proposal(proposal)
    repo = validated["repository"]
    branch = validated["knowledge_branch"]
    base = validated["base_knowledge_commit"]
    initial = validated.get("initial_branch_proposal", False)
    try:
        commit_obj = api.request("GET", f"/repos/{repo}/commits/{quote(branch, safe='')}")
    except GitHubError as error:
        if error.code == "not_found":
            if initial:
                return {
                    "proposal_id": validated["proposal_id"],
                    "status": "ready_for_human_review",
                    "requires_human_approval": True,
                    "requires_human_action": True,
                    "remote_commit": None,
                    "base_knowledge_commit": None,
                    "note": "Initial branch creation requires explicit human approval.",
                }
            return {
                "proposal_id": validated["proposal_id"],
                "status": "branch_missing",
                "requires_human_action": True,
                "remote_commit": None,
                "base_knowledge_commit": base,
            }
        if error.code == "auth_or_permission_denied":
            return {
                "proposal_id": validated["proposal_id"],
                "status": "auth_or_permission_denied",
                "requires_human_action": True,
            }
        if error.code in {"unavailable_offline", "rate_limited"}:
            return {
                "proposal_id": validated["proposal_id"],
                "status": "unavailable_offline",
                "requires_human_action": False,
            }
        raise

    remote_sha = _validate_commit_sha((commit_obj or {}).get("sha"), "remote_commit")
    if base is None or remote_sha != base:
        return {
            "proposal_id": validated["proposal_id"],
            "status": "conflict_stale_revision",
            "requires_human_action": True,
            "remote_commit": remote_sha,
            "base_knowledge_commit": base,
        }
    return {
        "proposal_id": validated["proposal_id"],
        "status": "ready_for_human_review",
        "requires_human_approval": True,
        "requires_human_action": True,
        "remote_commit": remote_sha,
        "base_knowledge_commit": base,
    }
