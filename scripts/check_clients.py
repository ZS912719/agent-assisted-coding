"""Version/help checks and optional bounded marker calls; never certify mailbox/MCP success."""

import argparse
import json
from pathlib import Path
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from agent_knowledge.adapters import help_command, invocation
from agent_knowledge.coordinator import (client_environment, parse_output, read_json, redact,
                                        run_process, validate_config, write_json)
from agent_knowledge.errors import KnowledgeError

MARKER = "AK_CLIENT_PROBE_20261127"


def response_text(kind, output):
    """Only inspect assistant/final result fields, never an echoed user prompt."""
    texts = []
    for event in output["events"]:
        if kind == "codex":
            item = event.get("item", {})
            if event.get("type") == "item.completed" and item.get("type") == "agent_message":
                texts.append(item.get("text", ""))
        elif kind == "antigravity":
            texts.append(event.get("response", ""))
        elif kind == "claude" and event.get("type") == "result":
            texts.append(event.get("result", ""))
        elif kind == "opencode" and event.get("type") == "text":
            part = event.get("part", {})
            if isinstance(part, dict) and part.get("type") == "text":
                texts.append(part.get("text", ""))
        elif kind == "deepseek":
            for message in (event, event.get("message", {})):
                if isinstance(message, dict) and message.get("role") == "assistant":
                    content = message.get("content", "")
                    if isinstance(content, str):
                        texts.append(content)
                    elif isinstance(content, list):
                        texts.extend(c.get("text", "") for c in content if isinstance(c, dict))
            if event.get("type") in {"result", "complete", "completed", "final"}:
                texts.append(event.get("result", event.get("text", "")))
    return "\n".join(t for t in texts if isinstance(t, str))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True, help="JSON object with a clients mapping")
    parser.add_argument("--destination", required=True)
    parser.add_argument("--invoke", action="store_true", help="One real marker call per compatible client")
    parser.add_argument("--timeout", type=int, default=45)
    args = parser.parse_args()
    if not 1 <= args.timeout <= 120:
        parser.error("timeout must be between 1 and 120 seconds")
    root = Path(args.destination).resolve()
    root.mkdir(parents=True, exist_ok=False)
    clients = read_json(args.config)["clients"]
    report = {"clients": {}, "model_calls_attempted": 0, "mailbox_execution_verified": False}
    for name, client in clients.items():
        result = {"mcp_verified": False, "model_response_verified": False}
        try:
            if client["kind"] != name:
                raise KnowledgeError("Client mapping key must match kind")
            validate_config(dict(state="probe.sqlite", source=client["cwd"], space_id="probe", task="marker",
                                 author=client, reviewer=client))
            environment = client_environment(client)
            help_argv, required = help_command(client)
            help_result = run_process(help_argv, client["cwd"], "", 15, env=environment)
            version = run_process(client["command"] + ["--version"], client["cwd"], "", 15, env=environment)
            write_json(root / f"{name}.help.json", help_result)
            write_json(root / f"{name}.version.json", version)
            text = help_result["stdout"] + help_result["stderr"]
            result.update(cli_compatible=help_result["exit_code"] == 0 and all(f in text for f in required),
                          version=version["stdout"].strip())
            if args.invoke and result["cli_compatible"]:
                argv, stdin = invocation(client, f"Reply with exactly {MARKER}. Do not use tools, inspect files, change files, or start other agents.")
                report["model_calls_attempted"] += 1
                receipt = run_process(argv, client["cwd"], stdin, args.timeout, env=environment)
                write_json(root / f"{name}.process.json", receipt)
                result.update(exit_code=receipt["exit_code"], reason=receipt["reason"],
                              outcome="uncertain" if receipt["reason"] else "returned")
                try:
                    output = parse_output(receipt["stdout"])
                    write_json(root / f"{name}.events.json", output)
                    result.update(client_run_ids=output["client_run_ids"],
                                  model_response_verified=receipt["exit_code"] == 0 and not receipt["reason"]
                                  and response_text(name, output).strip() == MARKER)
                except (ValueError, KnowledgeError):
                    result["output_error"] = "Missing structured output"
        except (OSError, KnowledgeError, subprocess.SubprocessError) as error:
            result.update(cli_compatible=False, blocker=redact(str(error)))
        report["clients"][name] = result
        write_json(root / "report.json", report)
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
