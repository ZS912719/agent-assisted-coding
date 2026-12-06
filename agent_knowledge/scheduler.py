"""Compatibility shim forwarding to `agent_knowledge_local.scheduler`."""

from ._compat import alias_module, bootstrap_subpackages, warn_deprecated

if __name__ == "__main__":
    bootstrap_subpackages()
    warn_deprecated("ak-schedule", "ak-local")
    from agent_knowledge_local.scheduler import main
    raise SystemExit(main())
else:
    alias_module(__name__, "agent_knowledge_local.scheduler")
