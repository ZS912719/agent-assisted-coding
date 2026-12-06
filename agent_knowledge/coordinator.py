"""Compatibility shim forwarding to `agent_knowledge_local.coordinator`."""

from ._compat import alias_module, bootstrap_subpackages, warn_deprecated

if __name__ == "__main__":
    bootstrap_subpackages()
    warn_deprecated("ak-coordinate", "ak-local")
    from agent_knowledge_local.coordinator import main
    raise SystemExit(main())
else:
    alias_module(__name__, "agent_knowledge_local.coordinator")
