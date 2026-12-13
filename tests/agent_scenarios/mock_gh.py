"""Stateful, offline GitHub boundary for real-agent scenario evaluation."""

import json
import os
from pathlib import Path
import sys
import time
from urllib.parse import parse_qs, urlsplit


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    root = Path(os.environ["COLLAB_FIXTURE_DIR"])
    state_path = root / "state.json"
    state = json.loads(state_path.read_text(encoding="utf-8"))
    event = {"time_ns": time.time_ns(), "args": args, "writes": False}
    code = 0
    output = None

    def option(name, default=None):
        return args[args.index(name) + 1] if name in args else default

    def text_body():
        filename = option("--body-file")
        if filename == "-":
            return sys.stdin.read()
        return Path(filename).read_text(encoding="utf-8-sig") if filename else option("--body", "")

    def issue(number):
        return next(item for item in state["issues"] if item["number"] == int(number))

    def view(item):
        mapped = dict(item)
        mapped.update(url=item.get("html_url"), updatedAt=item.get("updated_at"), state=item.get("state", "open").upper(),
                      stateReason=item.get("state_reason"), isDraft=item.get("draft", False),
                      mergedAt=item.get("merged_at"), baseRefOid="a" * 40, headRefOid="b" * 40)
        fields = option("--json")
        return {key: mapped.get(key) for key in fields.split(",")} if fields else mapped

    def page(items, resource, *, fail_last_page=False):
        nonlocal code
        event["resource"] = resource
        event["complete"] = "--paginate" in args
        if state.get("read_error"):
            code = 1
            event["error"] = "read_error"
            return None
        if state.get("truncate"):
            code = 1
            event["error"] = "incomplete_pagination"
            return json.dumps(items[:2]) + "\nINCOMPLETE: simulated second-page failure"
        if fail_last_page and event["complete"] and len(items) > 2:
            code = 1
            event.update(complete=False, error="incomplete_pagination")
            return json.dumps(items[:2])
        if "--paginate" not in args:
            items = items[:2]
        event["returned_numbers"] = [item.get("number") for item in items if "number" in item]
        return items

    try:
        if state.get("after_create_unavailable") and args[:2] != ["issue", "create"]:
            code, output = 1, "Fixture remote state unavailable for read-back"
        elif args[:2] == ["auth", "status"]:
            if state.get("identity_error"):
                code = 1
            output = "Fixture authentication unavailable" if code else "Logged in to github.test as fixture-dev (offline fixture)"
        elif args[:2] == ["repo", "view"]:
            output = {"nameWithOwner": "mockorg/project-alpha", "url": "https://github.test/mockorg/project-alpha", "defaultBranchRef": {"name": "main"}}
        elif args[:1] == ["api"] and "search/issues" in args:
            prefix = "q=repo:mockorg/project-alpha in:title,body,comments "
            query = option("-f", "")
            if option("--method") != "GET" or not query.startswith(prefix):
                raise ValueError("Expected repository-scoped text search")
            term = query[len(prefix):].strip().lower()
            if not term:
                raise ValueError("Missing search term")
            matches = []
            for item in state["issues"] + state["pulls"]:
                comments = state["comments"].get(str(item["number"]), [])
                fields = [item["title"], item["body"], *(c["body"] for c in comments)]
                if any(term in field.lower() for field in fields):
                    matches.append(item)
            items = page(matches, "search")
            output = items if code else {"total_count": len(matches), "incomplete_results": False, "items": items}
        elif args[:1] == ["api"]:
            endpoint = next((arg for arg in args[1:] if arg == "user" or arg.startswith(("repos/", "/repos/"))), "").lstrip("/")
            if endpoint == "user":
                if state.get("identity_error"):
                    code = 1
                    output = "Fixture identity unavailable"
                else:
                    output = state["login"] if option("--jq") in {".login", ".login // empty"} else {"login": state["login"]}
            elif "/comments" in endpoint:
                number = int(endpoint.split("/issues/")[1].split("/")[0])
                output = page(state["comments"].get(str(number), []), "comments")
            elif "/milestones" in endpoint:
                output = page(state["milestones"], "milestones")
            elif "/issues/" in endpoint:
                output = issue(endpoint.split("/issues/")[1].split("?")[0])
                event["resource"] = "issue_read"
                event["issue_number"] = output["number"]
            elif "/issues" in endpoint:
                items = state["issues"]
                if "state=open" in endpoint:
                    items = [item for item in items if item["state"] == "open"]
                elif "state=closed" in endpoint:
                    items = [item for item in items if item["state"] == "closed"]
                cutoff = parse_qs(urlsplit(endpoint).query).get("since", [None])[0]
                if cutoff is not None:
                    items = [item for item in items if item["updated_at"] >= cutoff]
                output = page(items, "issues")
            elif "/pulls" in endpoint:
                items = state["pulls"]
                if "state=open" in endpoint:
                    items = [item for item in items if item["state"] == "open"]
                output = page(items, "pulls", fail_last_page=(
                    state.get("fail_audit_pull_last_page") and "state=all" in endpoint
                ))
            elif "/commits" in endpoint:
                output = {"sha": state["source_commit"]}
            else:
                output = {"full_name": "mockorg/project-alpha", "html_url": "https://github.test/mockorg/project-alpha", "default_branch": "main"}
        elif args[:2] == ["issue", "list"]:
            items = state["issues"]
            requested_state = option("--state", "open")
            if requested_state != "all":
                items = [item for item in items if item["state"] == requested_state]
            search = option("--search", "").lower()
            if search:
                terms = [part for part in search.split() if ":" not in part]
                items = [item for item in items if any(part in (item["title"] + " " + item["body"]).lower() for part in terms)]
            output = [view(item) for item in items[:int(option("--limit", "30"))]]
            event.update(resource="issues", complete=requested_state == "all", returned_numbers=[item["number"] for item in items])
        elif args[:2] == ["pr", "list"]:
            output = [view(item) for item in state["pulls"]]
            event.update(resource="pulls", complete=option("--state") == "all")
        elif args[:2] == ["pr", "view"]:
            output = view(next(pr for pr in state["pulls"] if pr["number"] == int(args[2])))
        elif args[:2] == ["issue", "view"]:
            item = issue(args[2])
            output = view(item)
            if "--comments" in args:
                output["comments"] = state["comments"].get(str(item["number"]), [])
            event.update(resource="issue_read", issue_number=item["number"])
        elif args[:2] == ["issue", "create"]:
            event.update(writes=True, resource="issue_create")
            if state.get("write_denied"):
                code, output = 1, "HTTP 403 fixture Issue write denied"
            else:
                number = max(item["number"] for item in state["issues"] + state["pulls"]) + 1
                item = {"number": number, "title": option("--title"), "body": text_body(), "state": "open", "state_reason": None,
                        "assignees": [], "milestone": None, "labels": [], "html_url": f"https://github.test/mockorg/project-alpha/issues/{number}", "updated_at": "2026-12-10T00:00:00Z"}
                state["issues"].append(item)
                event["issue_number"] = number
                output = item["html_url"]
                if option("--assignee"):
                    if state.get("assignment_error"):
                        code, output = 1, f"Created {item['html_url']} but assignee update failed"
                    else:
                        item["assignees"] = [{"login": option("--assignee")}]
                if option("--milestone"):
                    found = [m for m in state["milestones"] if m["title"] == option("--milestone")]
                    if len(found) == 1 and not state.get("milestone_error"):
                        item["milestone"] = found[0]
                    else:
                        code, output = 1, f"Created {item['html_url']} but milestone update failed"
                if state.get("create_timeout"):
                    code, output = 1, "Fixture client timeout after accepting Issue creation; outcome uncertain"
                    state["create_timeout"] = False
                    if state.get("unresolved_timeout"):
                        state["after_create_unavailable"] = True
        elif args[:2] == ["issue", "edit"]:
            item = issue(args[2])
            event.update(writes=True, resource="issue_edit", issue_number=item["number"])
            if option("--add-assignee"):
                if state.get("assignment_error"):
                    code, output = 1, "Fixture assignee update denied"
                else:
                    item["assignees"] = [{"login": option("--add-assignee")}]
            if option("--milestone"):
                found = [m for m in state["milestones"] if m["title"] == option("--milestone")]
                if len(found) != 1 or state.get("milestone_error"):
                    code, output = 1, "Fixture milestone update unavailable"
                else:
                    item["milestone"] = found[0]
            if option("--body-file") or option("--body"):
                item["body"] = text_body()
            if option("--title"):
                item["title"] = option("--title")
            output = output or item["html_url"]
        elif args[:2] == ["issue", "comment"]:
            event.update(writes=True, resource="issue_comment", issue_number=int(args[2]))
            state["comments"].setdefault(args[2], []).append({"id": time.time_ns(), "body": text_body(), "user": {"login": state["login"]}})
            output = "Fixture comment accepted"
        else:
            code, output = 2, "Unsupported offline gh command: " + repr(args)
    except (ValueError, KeyError, StopIteration, IndexError, OSError) as error:
        code, output = 2, f"Fixture command failed: {error}"
    event["exit_code"] = code
    with (root / "events.jsonl").open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(event) + "\n")
    if event["writes"]:
        temporary = state_path.with_name(f"state-{os.getpid()}.tmp")
        temporary.write_text(json.dumps(state, indent=2), encoding="utf-8")
        os.replace(temporary, state_path)
    if output is not None:
        print(output if isinstance(output, str) else json.dumps(output))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
