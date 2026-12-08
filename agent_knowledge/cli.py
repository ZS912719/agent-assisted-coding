"""Root CLI dispatcher for `ak`.

The local multi-agent execution plugin (`ak-local`) has moved to
https://github.com/ZS912719/stop-being-a-humain-api.git.
`ak github ...` remains available as a deprecated compatibility wrapper for `ak-github`.
"""

import argparse
import sys

from ._compat import warn_deprecated

EXTRACTED_REPO_URL = "https://github.com/ZS912719/stop-being-a-humain-api.git"


def main(argv=None):
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    values = list(sys.argv[1:] if argv is None else argv)
    if values[:1] == ["github"]:
        warn_deprecated("ak github", "ak-github")
        from .github_tasks import main as github_main

        return github_main(values[1:])
    parser = argparse.ArgumentParser(
        prog="ak",
        description=(
            f"Agent Knowledge CLI. Local execution (`ak-local`) moved to {EXTRACTED_REPO_URL}; "
            "use `ak-github` or `ak github` for GitHub collaboration."
        ),
    )
    subcommands = parser.add_subparsers(dest="command")
    subcommands.add_parser("github", help="Run lightweight GitHub task CLI/MCP (deprecated; use ak-github)", add_help=False)
    if not values or values[0] in {"-h", "--help"}:
        parser.print_help()
        return 0
    print(
        f"Local execution (`ak-local`) has been extracted to {EXTRACTED_REPO_URL}. "
        "Install `ak-local` from that repository, or use `ak-github` / `ak github` here.",
        file=sys.stderr,
    )
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
