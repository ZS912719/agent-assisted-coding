"""CLI entry point for `ak-sync`."""

import argparse
import json
from pathlib import Path
import sys

from agent_knowledge_github import CollaborationTools, GitHubAPI, sanitize_error_text, utf8_stdio

from .coordinator import HUMAN_SYNC_DECISIONS, SyncCoordinator
from .store import SyncQueueStore


def main(argv=None):
    utf8_stdio()
    parser = argparse.ArgumentParser(
        prog="ak-sync",
        description="Decoupled synchronization coordinator bridging local execution receipts to GitHub collaboration.",
    )
    parser.add_argument("--sync-dir", default=".local/sync", help="Durable queue directory")
    parser.add_argument("--repo", required=True, help="GitHub owner/name")
    parser.add_argument(
        "--allow-writes",
        action="store_true",
        help="Allow remote progress writes after explicit authorization",
    )
    commands = parser.add_subparsers(dest="command", required=True)

    ingest = commands.add_parser("ingest", help="Read local execution handoff receipts into the sync queue")
    ingest.add_argument("--handoff-dir", required=True)
    ingest.add_argument("--state", dest="intended_state")
    ingest.add_argument("--candidate-ref")
    ingest.add_argument("--task-digest")

    intent = commands.add_parser("enqueue-intent", help="Queue an authorized in-flight progress intent")
    intent.add_argument("--input", required=True, help="JSON file with progress intent fields")

    run_cmd = commands.add_parser("run", help="Run one sync and reconnect-reconciliation pass")
    run_cmd.add_argument("--allow-repost-confirmed-absent", action="store_true")

    reconcile_cmd = commands.add_parser("reconcile", help="Alias for one reconnect-reconciliation pass")
    reconcile_cmd.add_argument("--allow-repost-confirmed-absent", action="store_true")

    commands.add_parser("status", help="Inspect pending sync and human-action-required items")

    resolve = commands.add_parser("resolve", help="Record an explicit human sync resolution")
    resolve.add_argument("sync_id")
    resolve.add_argument("--decision", choices=sorted(HUMAN_SYNC_DECISIONS), required=True)
    resolve.add_argument("--note", required=True)
    resolve.add_argument("--actor", required=True)

    qp = commands.add_parser("queue-proposal", help="Queue a knowledge-proposal (1.0) offline")
    qp.add_argument("--input", required=True)

    commands.add_parser("check-proposals", help="Verify queued knowledge proposals against remote branch tip")

    args = parser.parse_args(argv)
    api = GitHubAPI()
    try:
        store = SyncQueueStore(args.sync_dir)
        tools = CollaborationTools(args.repo, api=api, allow_writes=args.allow_writes)
        coord = SyncCoordinator(store, tools)
        if args.command == "ingest":
            result = coord.ingest_handoff_dir(
                args.handoff_dir,
                intended_state=args.intended_state,
                expected_candidate_ref=args.candidate_ref,
                expected_task_digest=args.task_digest,
            )
        elif args.command == "enqueue-intent":
            payload = json.loads(Path(args.input).read_text(encoding="utf-8-sig"))
            result = coord.enqueue_progress_intent(
                request_id=payload["request_id"],
                repository=payload.get("repository", args.repo),
                issue_number=payload["issue_number"],
                expected_task_digest=payload["expected_task_digest"],
                intended_state=payload["intended_state"],
                worker=payload["worker"],
                device=payload["device"],
                summary=payload["summary"],
                artifacts=payload.get("artifacts"),
            )
        elif args.command in {"run", "reconcile"}:
            result = coord.sync_once(
                allow_repost_confirmed_absent=args.allow_repost_confirmed_absent
            )
        elif args.command == "status":
            result = coord.status()
        elif args.command == "resolve":
            result = coord.resolve_human(args.sync_id, args.decision, args.note, args.actor)
        elif args.command == "queue-proposal":
            proposal = json.loads(Path(args.input).read_text(encoding="utf-8-sig"))
            result = coord.enqueue_knowledge_proposal(proposal)
        else:
            result = coord.check_knowledge_proposals()
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (ValueError, KeyError, OSError, TypeError, json.JSONDecodeError) as error:
        print(f"Sync coordinator error: {sanitize_error_text(error, api.token)}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
