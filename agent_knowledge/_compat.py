"""Compatibility helpers bridging legacy `agent_knowledge.*` imports to extracted subpackages."""

import importlib
from pathlib import Path
import sys
import warnings


def bootstrap_subpackages():
    """Make workspace subpackages importable in editable/source-checkout runs."""
    repo_root = Path(__file__).resolve().parents[1]
    for relative in (
        "packages/shared-contracts",
        "packages/local-execution",
        "packages/github-collaboration",
        "packages/sync-coordinator",
    ):
        candidate = repo_root / relative
        if candidate.is_dir():
            text = str(candidate)
            if text not in sys.path:
                sys.path.insert(0, text)


def alias_module(alias_name, target_name):
    """Alias a legacy module name to its extracted implementation module."""
    bootstrap_subpackages()
    target = importlib.import_module(target_name)
    sys.modules[alias_name] = target
    parent_name, _, attr = alias_name.rpartition(".")
    if parent_name and parent_name in sys.modules:
        setattr(sys.modules[parent_name], attr, target)
    return target


def warn_deprecated(entry_point, replacement="ak-local"):
    """Emit a DeprecationWarning for merged legacy CLI entry points (0.2.0 -> 1.0.0 removal)."""
    warnings.warn(
        f"'{entry_point}' is deprecated since 0.2.0 and scheduled for removal in 1.0.0; use '{replacement}' instead.",
        DeprecationWarning,
        stacklevel=2,
    )


def coordinate_main(argv=None):
    bootstrap_subpackages()
    warn_deprecated("ak-coordinate", "ak-local")
    from agent_knowledge_local.coordinator import main

    return main(argv)


def schedule_main(argv=None):
    bootstrap_subpackages()
    warn_deprecated("ak-schedule", "ak-local")
    from agent_knowledge_local.scheduler import main

    return main(argv)
