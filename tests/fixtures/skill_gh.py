"""Offline gh boundary for the documented Skill command walkthrough, not a gh replacement."""

import json
import os
from pathlib import Path
import sys


def main():
    state_path = Path(os.environ["SKILL_GH_STATE"])
    state = json.loads(state_path.read_text(encoding="utf-8"))
    args = sys.argv[1:]
    if "--repo" in args:
        assert args[args.index("--repo") + 1] == "fixture/project"
    state["calls"].append(args)
    outcome = 0
    output = None
    if args[:2] == ["auth", "status"]:
        output = "Authenticated fixture account"
    elif args[:2] == ["issue", "view"]:
        assert args[2] == "7"
        fields = args[args.index("--json") + 1].split(",")
        output = {key: state["issue"][key] for key in fields}
    elif args[:1] == ["api"]:
        endpoint = next(arg for arg in args[1:] if arg.startswith("repos/"))
        if os.environ.get("SKILL_FAIL_READ") == "1":
            print("Fixture remote read unavailable", file=sys.stderr)
            outcome = 1
        elif endpoint == "repos/fixture/project/issues/7/comments?per_page=100":
            comments = state["comments"] if "--paginate" in args else state["comments"][:100]
            output = "\n".join(json.dumps(comment) for comment in comments)
        elif endpoint == "repos/fixture/project/issues?state=open&per_page=100":
            output = json.dumps({"number": state["issue"]["number"], "title": state["issue"]["title"]})
        else:
            raise ValueError(f"Unexpected fixture endpoint: {endpoint}")
    elif args[:2] == ["pr", "view"]:
        assert args[2] == "codex/fixture"
        output = state["pr"]
    elif args[:2] == ["issue", "comment"]:
        assert args[2] == "7"
        body = Path(args[args.index("--body-file") + 1]).read_text(encoding="utf-8")
        state["published_comments"].append(body)
        state["comments"].append({"id": 102, "body": body, "html_url": "https://github.com/fixture/project/issues/7#issuecomment-102"})
        if os.environ.get("SKILL_WRITE_TIMEOUT") == "1":
            print("Fixture timeout after accepting write", file=sys.stderr)
            outcome = 1
        else:
            output = "https://github.com/fixture/project/issues/7#issuecomment-102"
    elif args[:2] == ["pr", "create"]:
        assert args[args.index("--head") + 1] == "codex/fixture"
        assert args[args.index("--base") + 1] == "main"
        body = Path(args[args.index("--body-file") + 1]).read_text(encoding="utf-8")
        state["created_prs"].append({"body": body, "draft": "--draft" in args})
        output = "https://github.com/fixture/project/pull/8"
    else:
        raise ValueError(f"Unsupported walkthrough command: {args}")
    state_path.write_text(json.dumps(state), encoding="utf-8")
    if output is not None:
        print(output if isinstance(output, str) else json.dumps(output))
    return outcome


if __name__ == "__main__":
    raise SystemExit(main())
