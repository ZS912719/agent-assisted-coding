"""Newline-delimited stdio MCP, pinned to the 2025-06-18 protocol."""

import json
import sys

def serve(service, incoming=None, outgoing=None):
    from .client import Client
    from .team import INSTRUCTIONS
    return serve_client(Client(service, agent=True), INSTRUCTIONS, incoming, outgoing)


def serve_client(client, instructions, incoming=None, outgoing=None):
    """Serve a tool client without requiring a particular storage backend."""
    incoming, outgoing = incoming or sys.stdin, outgoing or sys.stdout
    for stream in (incoming, outgoing):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    initialized = False
    ready = False
    for line in incoming:
        message = {}
        try:
            message = json.loads(line)
            method = message["method"]
            params = message.get("params", {})
            if method == "initialize":
                initialized = True
                result = {"protocolVersion": "2025-06-18", "capabilities": {"tools": {}}, "serverInfo": {"name": "agent-knowledge", "version": "0.1.0"}, "instructions": instructions}
            elif method == "notifications/initialized" and initialized:
                ready = True
                continue
            elif method.startswith("notifications/"):
                continue
            elif "id" not in message:
                raise ValueError("Requests require an ID; only notifications/* are notifications")
            elif method == "ping":
                result = {}
            elif not ready:
                raise ValueError("MCP initialization required")
            elif method == "tools/list":
                result = {"tools": client.schemas()}
            elif method == "tools/call":
                try:
                    value = client.call(params["name"], params.get("arguments", {}))
                    result = {"content": [{"type": "text", "text": json.dumps(value, ensure_ascii=False)}], "isError": False}
                except Exception as error:
                    result = {"content": [{"type": "text", "text": f"{type(error).__name__}: {error}"}], "isError": True}
            else:
                raise ValueError("Unknown MCP method")
            response = {"jsonrpc": "2.0", "id": message.get("id"), "result": result}
        except Exception as error:
            response = {"jsonrpc": "2.0", "id": message.get("id") if isinstance(message, dict) else None, "error": {"code": -32600, "message": str(error)}}
        if not isinstance(message, dict) or "id" in message:
            outgoing.write(json.dumps(response, ensure_ascii=False) + "\n")
            outgoing.flush()
