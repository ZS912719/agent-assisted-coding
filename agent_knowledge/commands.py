"""Focused optional utilities. Ordinary repository collaboration uses gh and Git."""

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import shutil
import uuid

from agent_knowledge_contracts import INTENDED_STATES, KnowledgeError, validate_knowledge_proposal
from agent_knowledge_github import (
    GitHubAPI,
    GitHubError,
    ProgressService,
    sanitize_error_text,
    utf8_stdio,
    validate_progress_payload,
)
from agent_knowledge_github.knowledge import fetch_knowledge_reference, read_knowledge_document
from agent_knowledge_sync import SyncCoordinator, SyncQueueStore
from agent_knowledge_sync.coordinator import HUMAN_SYNC_DECISIONS


def load_json(path):
    raw = sys.stdin.read() if path == "-" else Path(path).read_text(encoding="utf-8-sig")
    value = json.loads(raw)
    if not isinstance(value, dict):
        raise ValueError("Input must be one JSON object")
    return value


def verify_write_identity(api, repository):
    """The optional REST token must match gh on the supported github.com host."""
    result = subprocess.run(
        ["gh", "api", "--hostname", "github.com", "user", "--jq", ".login"],
        capture_output=True, text=True, timeout=30, check=False,
    )
    if result.returncode or not result.stdout.strip():
        raise GitHubError("Cannot establish gh identity on github.com", code="auth_or_permission_denied")
    login = (api.request("GET", "/user") or {}).get("login")
    if not isinstance(login, str) or login.casefold() != result.stdout.strip().casefold():
        raise GitHubError("REST token and target-host gh identities differ", code="auth_or_permission_denied")
    # Bind repository existence/access to the same REST identity before any write.
    metadata = api.request("GET", f"/repos/{repository}") or {}
    if str(metadata.get("full_name", "")).casefold() != repository.casefold():
        raise ValueError("Repository identity could not be verified")


def backup_receipts(directory):
    """Explicit receipt destinations must not silently overwrite unknown old data."""
    requested = Path(directory).absolute()
    if requested.is_symlink():
        raise ValueError("Receipt directory must not be a symbolic link")
    if not requested.exists() or not any(requested.iterdir()):
        return
    for path in requested.rglob("*"):
        if path.is_symlink() or path.is_dir() or path.suffix != ".json":
            raise ValueError("Unknown content in receipt directory")
        record = json.loads(path.read_text(encoding="utf-8-sig"))
        if not isinstance(record, dict) or not {"repository", "issue", "digest"} <= record.keys():
            raise ValueError("Unrecognized legacy progress receipt")
    backups = requested.parent / (requested.name + ".backups")
    if backups.is_symlink():
        raise ValueError("Receipt backup directory must not be a symbolic link")
    backups.mkdir(exist_ok=True)
    shutil.copytree(requested, backups / uuid.uuid4().hex)


def parser():
    result = argparse.ArgumentParser(prog="agent-collab", description=__doc__)
    result.add_argument("--repo", required=True, help="GitHub owner/name (optional REST utilities support github.com)")
    result.add_argument("--host", default=os.environ.get("GH_HOST") or "github.com", choices=["github.com"],
                        help="REST host; inherits GH_HOST and refuses unsupported hosts")
    result.add_argument("--allow-writes", action="store_true", help="Authorize the selected remote progress write")
    result.add_argument("--sync-dir", help="Explicit private queue directory for sync/proposal operations")
    result.add_argument("--receipts-dir", help="Optional private progress receipt directory")
    domains = result.add_subparsers(dest="domain", required=True)
    progress = domains.add_parser("progress").add_subparsers(dest="action", required=True)
    progress.add_parser("inspect").add_argument("--issue", required=True, type=int)
    progress.add_parser("publish").add_argument("--input", required=True)
    knowledge = domains.add_parser("knowledge").add_subparsers(dest="action", required=True)
    for action in ("check", "read"):
        knowledge.add_parser(action).add_argument("--input", required=True)
    proposals = knowledge.add_parser("proposal").add_subparsers(dest="proposal_action", required=True)
    proposals.add_parser("queue").add_argument("--input", required=True)
    proposals.add_parser("check")
    sync = domains.add_parser("sync").add_subparsers(dest="action", required=True)
    sync.add_parser("enqueue").add_argument("--input", required=True)
    ingest = sync.add_parser("ingest")
    ingest.add_argument("--handoff-dir", required=True)
    ingest.add_argument("--state", dest="intended_state")
    ingest.add_argument("--candidate-ref")
    ingest.add_argument("--task-digest")
    sync.add_parser("status")
    sync.add_parser("run")
    resolve = sync.add_parser("resolve")
    resolve.add_argument("sync_id")
    resolve.add_argument("--decision", required=True, choices=sorted(HUMAN_SYNC_DECISIONS))
    resolve.add_argument("--note", required=True)
    resolve.add_argument("--actor", required=True)
    review = domains.add_parser("review").add_subparsers(dest="action", required=True).add_parser("run")
    review.add_argument("--checkout", default=".")
    review.add_argument("--mode", choices=("task", "pr"), required=True)
    review.add_argument("--base", required=True)
    review.add_argument("--head", default="HEAD")
    for field in ("subject", "config", "destination"):
        review.add_argument(f"--{field}", required=True)
    return result


def dispatch(args, api):
    if args.host != "github.com":
        raise ValueError("Optional REST utilities support github.com only; select the host explicitly")
    service = ProgressService(args.repo, api=api, allow_writes=args.allow_writes, receipts_dir=args.receipts_dir)
    if args.domain == "progress":
        if args.action == "inspect":
            return service.inspect_remote_progress(args.issue)
        if not args.allow_writes:
            raise ValueError("Progress publishing requires --allow-writes")
        payload = load_json(args.input)
        validate_progress_payload(**payload)
        verify_write_identity(api, service.repository)
        if args.receipts_dir:
            backup_receipts(args.receipts_dir)
        return service.report_progress(**payload)
    if args.domain == "knowledge" and args.action != "proposal":
        payload = load_json(args.input)
        if args.action == "check":
            return fetch_knowledge_reference(api, service.repository, **payload)
        return read_knowledge_document(api, service.repository, **payload)
    if args.domain == "review":
        from .overlap import run_review
        return run_review(args.checkout, service.repository, args.mode, args.base, args.head,
                          load_json(args.subject), load_json(args.config), args.destination)

    if not args.sync_dir:
        raise ValueError("Sync/proposal operations require an explicit --sync-dir")
    store = SyncQueueStore(args.sync_dir)
    store.validate_existing()
    coordinator = SyncCoordinator(store, service)
    if args.domain == "sync" and args.action == "status":
        return coordinator.status()
    if args.domain == "sync" and args.action == "run":
        if not args.allow_writes:
            raise ValueError("Remote synchronization requires --allow-writes")
        verify_write_identity(api, service.repository)
    # Parse and validate local inputs before taking a backup or altering any queue state.
    payload = load_json(args.input) if hasattr(args, "input") else None
    if args.domain == "knowledge" and args.proposal_action == "queue":
        validated_proposal = validate_knowledge_proposal(payload)
        if validated_proposal["repository"].casefold() != service.repository.casefold():
            raise ValueError("Queued proposal repository differs from selected repository")
        payload = dict(validated_proposal, repository=service.repository)
    elif args.domain == "sync" and args.action == "enqueue":
        if payload.get("repository", service.repository).casefold() != service.repository.casefold():
            raise ValueError("Queued repository differs from selected repository")
        payload = dict(payload, repository=service.repository)
    elif args.domain == "sync" and args.action == "ingest":
        if args.intended_state is not None and args.intended_state not in INTENDED_STATES:
            raise ValueError("Invalid intended_state")
        coordinator.prepare_handoff_receipts(args.handoff_dir, expected_repository=service.repository)
    store.backup_before_write()
    if args.domain == "knowledge":
        if args.proposal_action == "queue":
            return coordinator.enqueue_knowledge_proposal(payload)
        return {"proposals": coordinator.check_knowledge_proposals()}
    if args.action == "enqueue":
        return coordinator.enqueue_progress_intent(**payload)
    if args.action == "ingest":
        result = coordinator.ingest_handoff_dir(args.handoff_dir, intended_state=args.intended_state,
                                               expected_candidate_ref=args.candidate_ref,
                                               expected_task_digest=args.task_digest,
                                               expected_repository=service.repository)
        result["human_action_required"] = coordinator.status()["human_action_required"]
        return result
    if args.action == "resolve":
        return coordinator.resolve_human(args.sync_id, args.decision, args.note, args.actor)
    return coordinator.sync_once()


def outcome_exit_code(value):
    if isinstance(value, list):
        return 3 if any(outcome_exit_code(item) for item in value if isinstance(item, dict)) else 0
    if value.get("requires_human_action") or value.get("status") in {"incomplete", "unavailable_offline"} or value.get("receipt_warning"):
        return 3
    if value.get("availability_status", "resolved") != "resolved":
        return 3
    if any(value.get(key) for key in ("human_action_required", "reconciling", "unavailable_offline", "deferred_backoff")):
        return 3
    if any(outcome_exit_code(value[key]) for key in ("proposals", "receipt", "remote_check") if isinstance(value.get(key), (dict, list))):
        return 3
    return 0


def main(argv=None, *, api=None):
    utf8_stdio()
    args = parser().parse_args(argv)
    api = api or GitHubAPI()
    try:
        value = dispatch(args, api)
        print(json.dumps(value, ensure_ascii=False, indent=2))
        return outcome_exit_code(value)
    except GitHubError as error:
        uncertain = error.code == "uncertain_write"
        value = {"outcome": error.code, "requires_human_action": uncertain}
        print(json.dumps(value))
        print(sanitize_error_text(error, getattr(api, "token", "")), file=sys.stderr)
        return 3 if uncertain else 1
    except (ValueError, KeyError, TypeError, OSError, KnowledgeError, subprocess.SubprocessError) as error:
        print(json.dumps({"outcome": "invalid_input"}))
        print(sanitize_error_text(error, getattr(api, "token", "")), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
