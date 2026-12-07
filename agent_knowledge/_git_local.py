"""Local Git snapshot helpers for review/CI callers; never imported by github-collaboration."""

import subprocess


def _text_field(value, name, maximum=4000):
    if not isinstance(value, str) or not value.strip() or len(value) > maximum or "\x00" in value:
        raise ValueError(f"Invalid {name}")
    return value


def git(checkout, *args):
    result = subprocess.run(
        ["git", "-C", str(checkout), *args],
        capture_output=True,
        encoding="utf-8",
        errors="replace",
        timeout=30,
    )
    if result.returncode:
        raise ValueError("Git operation failed; verify checkout and fetch required revisions")
    return result.stdout


def revision(checkout, ref):
    _text_field(ref, "Git revision", 200)
    if ref.startswith("-"):
        raise ValueError("Git revisions cannot be options")
    return git(checkout, "rev-parse", "--verify", "--end-of-options", ref + "^{commit}").strip()


def context_snapshot(checkout, ref="HEAD"):
    commit = revision(checkout, ref)
    paths = ("AGENTS.md", "docs/capabilities.md", "docs/github-first.md")
    available = set(git(checkout, "ls-tree", "-r", "--name-only", commit).splitlines())
    paths += tuple(sorted(p for p in available if p.startswith("docs/decisions/") and p.endswith(".md")))
    files = {path: git(checkout, "show", f"{commit}:{path}") for path in paths if path in available}
    if sum(len(value) for value in files.values()) > 200_000:
        raise ValueError("Shared context exceeds limit; narrow context before review")
    return {"revision": commit, "files": files, "missing": [p for p in paths if p not in available]}
