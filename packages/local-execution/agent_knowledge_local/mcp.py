"""Newline-delimited stdio MCP adapter using shared-contracts framing."""

from agent_knowledge_contracts.mcp import serve_client


def serve(service, incoming=None, outgoing=None, server_name="agent-knowledge-local"):
    from .client import Client
    from .team import INSTRUCTIONS

    return serve_client(Client(service, agent=True), INSTRUCTIONS, incoming, outgoing, server_name=server_name)


__all__ = ["serve", "serve_client"]
