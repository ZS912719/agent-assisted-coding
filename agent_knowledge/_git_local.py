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
