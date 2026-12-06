"""Local execution CLI (`ak-local`)."""

import argparse
from dataclasses import replace
import json
import os
from pathlib import Path
import sys

from .backup import backup, restore
from .client import Client, OPERATOR_METHODS
from .errors import KnowledgeError
from .host import OllamaHost
from .service import Identity, Service
from .store import RecordStore


def main(argv=None):
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    values = list(sys.argv[1:] if argv is None else argv)
    if values[:1] == ["schedule"]:
        from .scheduler import main as schedule_main

        return schedule_main(values[1:])
    if values[:1] == ["coordinate"]:
        from .coordinator import main as coordinate_main

        return coordinate_main(values[1:])
    parser = argparse.ArgumentParser(prog="ak-local")
    parser.add_argument(
        "--state",
        default=".local/state.sqlite",
        help="SQLite file or PostgreSQL DSN (prefer AK_DATABASE_URL environment variable for secrets)",
    )
    parser.add_argument(
        "--agent-id",
        help="Stable local agent routing ID; defaults to AK_AGENT_ID (not authentication)",
    )
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("schedule", help="Run the local mailbox scheduler", add_help=False)
    commands.add_parser("coordinate", help="Run the legacy revision coordinator", add_help=False)
    call = commands.add_parser("call", help="Call an application method using a JSON input file")
    call.add_argument("method", choices=sorted(OPERATOR_METHODS))
    call.add_argument("--input", required=True, help="UTF-8 JSON file, or - for stdin")
    commands.add_parser("mcp", help="Run the local-execution stdio MCP server")
    commands.add_parser("methods", help="List local-execution agent tool schemas")
    review = commands.add_parser("review-show", help="Display an exact candidate diff and review summary")
    review.add_argument("proposal")
    team_review = commands.add_parser("team-review", help="Display the exact preflight, inbox and digest for human approval")
    team_review.add_argument("check")
    configure = commands.add_parser("configure", help="Open the local MCP plugin settings & reconciliation window")
    configure.add_argument("--space-id", help="Initially selected managed project")
    opencode = commands.add_parser("opencode-config", help="Print an OpenCode MCP config fragment without changing settings")
    opencode.add_argument("--server-name", default="team-knowledge")
    opencode.add_argument("--config-version", type=int, choices=(1, 2), default=2)
    host = commands.add_parser("host", help="Send exact context to local Ollama and record a receipt")
    host.add_argument("--offer", required=True)
    host.add_argument("--model", required=True)
    host.add_argument("--prompt", required=True)
    for name in ("backup", "restore"):
        command = commands.add_parser(name)
        command.add_argument("destination")
        if name == "restore":
            command.add_argument("--source", required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "opencode-config":
            from .opencode import build_config

            result = build_config(
                args.state,
                args.agent_id,
                args.server_name,
                args.config_version,
                module="agent_knowledge_local",
            )
        elif args.command == "restore":
            result = restore(args.source, args.destination)
        else:
            location = os.environ.get("AK_DATABASE_URL", args.state)
            if not location.startswith(("postgres://", "postgresql://")):
                Path(location).resolve().parent.mkdir(parents=True, exist_ok=True)
                location = str(Path(location).resolve())
            service = Service(
                RecordStore(location),
                Identity.local(operator=args.command != "mcp", adapter=args.command == "host"),
            )
            if args.agent_id is not None:
                service.identity = replace(service.identity, agent_id=args.agent_id)
            if args.command == "mcp":
                from .mcp import serve

                serve(service)
                return 0
            if args.command == "configure":
                from .settings import show_settings

                show_settings(service, args.space_id)
                return 0
            if args.command == "call":
                data = sys.stdin.read() if args.input == "-" else Path(args.input).read_text(encoding="utf-8-sig")
                result = Client(service).call(args.method, json.loads(data))
            elif args.command == "methods":
                result = Client(service, agent=True).schemas()
            elif args.command == "team-review":
                result = service.inspect_work(args.check)
            elif args.command == "review-show":
                packet = service.review_packet(args.proposal)
                proposal = packet["proposal"]
                print(
                    f"Proposal: {proposal['id']}  version: {proposal['version']}\n"
                    f"Base: {proposal['base']}\nCandidate: {proposal['candidate']}\n"
                    f"Approval digest: {proposal['approval_digest']}\n"
                    f"Evidence digest: {packet['current_evidence_digest']}\n"
                    f"Status: {proposal['review_status']} / {proposal['publication_status']}"
                )
                print(proposal["diff"])
                result = {"evidence": packet["evidence"], "policy": packet["policy"], "rationale": proposal["rationale"]}
            elif args.command == "host":
                result = OllamaHost(service).chat(args.offer, args.model, args.prompt)
            else:
                result = backup(service, args.destination)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (KnowledgeError, ValueError, KeyError, OSError, ImportError) as error:
        print(f"{type(error).__name__}: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
