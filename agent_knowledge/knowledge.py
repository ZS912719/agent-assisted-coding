"""Compatibility shim forwarding to `agent_knowledge_local.knowledge`."""

from ._compat import alias_module

alias_module(__name__, "agent_knowledge_local.knowledge")
