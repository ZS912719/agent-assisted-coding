"""Trusted CI orchestration; untrusted source is inspected only as exported text."""

import argparse
import base64
import json
import os
import re
import sys
import subprocess
from pathlib import Path

from agent_knowledge_github import GitHubAPI, ProgressService, issue_number, repository_name
from .overlap import render_summary, run_review, subject_digest, validate_report, write_json


def sha(value):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{40}", value):
        raise ValueError("Expected an exact GitHub commit SHA")
    return value


def stable_context(value):
    """Exclude our own review summaries and noisy timestamps from requirement bindings."""
    if isinstance(value, dict):
        return {key: stable_context(item) for key, item in value.items() if key != "updated_at"}
    if isinstance(value, list):
        return [stable_context(item) for item in value if not (
            isinstance(item, dict) and item.get("user", {}).get("login") == "github-actions[bot]"
            and item.get("user", {}).get("type") == "Bot"
            and item.get("body", "").startswith("<!-- agent-knowledge:overlap:"))]
    return value


def prepare_subject(api, repository, mode, number, checkout):
    repository_name(repository)
    issue_number(number)
    tasks = ProgressService(repository, api=api)
    subject = {"target_number": number, "related_work": tasks.related_work()}
    if mode == "task":
        subject["task_packet"] = tasks.get_task(number)
        if subject["task_packet"]["task"].get("state") == "closed":
            raise ValueError("Task is closed; reopen before preflight")
        commits = api.request("GET", f"/repos/{repository}/commits?per_page=1")
        base = head = sha(commits[0]["sha"])
    elif mode == "pr":
        pr = api.request("GET", f"/repos/{repository}/pulls/{number}")
        if pr["state"] != "open" or pr["base"]["repo"]["full_name"].lower() != repository.lower():
            raise ValueError("Expected an open PR targeting the configured repository")
        base, head = sha(pr["base"]["sha"]), sha(pr["head"]["sha"])
        subject["pull_request"] = {key: pr.get(key) for key in ("number", "title", "body", "html_url", "state", "updated_at")}
        numbers = sorted(set(int(n) for n in re.findall(r"(?<![A-Za-z0-9_/])#([1-9][0-9]*)\b", pr.get("body") or "")))
        if len(numbers) > 20:
            raise ValueError("Too many linked Issue references")
        subject["linked_issues"] = []
        for linked in numbers:
            if linked != number:
                item = api.request("GET", f"/repos/{repository}/issues/{linked}")
                if "pull_request" not in item:
                    subject["linked_issues"].append(tasks.get_task(linked))
    else:
        raise ValueError("Expected task or pr mode")
    subject = stable_context(subject)
    if len(json.dumps(subject)) > 1_000_000:
        raise ValueError("Task context exceeds 1 MB; narrow related work before review")
    return {"repository": repository, "mode": mode, "number": number, "base_sha": sha(base),
            "head_sha": sha(head), "subject": subject}


def fetch_source(repository, metadata, destination):
    """Fetch exact objects into a bare repository; never check out untrusted source."""
    repository_name(repository)
    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN", "")
    if not token:
        raise ValueError("GitHub read token required for source fetch")
    destination = Path(destination).resolve()
    destination.mkdir(parents=True, exist_ok=False)
    environment = dict(os.environ)
    authorization = base64.b64encode(("x-access-token:" + token).encode()).decode()
    environment.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_COUNT="2",
        GIT_CONFIG_KEY_0="http.https://github.com/.extraheader", GIT_CONFIG_VALUE_0="AUTHORIZATION: basic " + authorization,
        GIT_CONFIG_KEY_1="credential.helper", GIT_CONFIG_VALUE_1="")
    commands = [["git", "init", "--bare", str(destination)],
                ["git", "-C", str(destination), "fetch", "--no-tags", "--depth=1",
                 f"https://github.com/{repository}.git", sha(metadata["base_sha"]), sha(metadata["head_sha"])]]
    for command in commands:
        result = subprocess.run(command, env=environment, capture_output=True, timeout=120)
        if result.returncode:
            raise ValueError("Pinned source fetch failed; verify token access and commit availability")


def publish(api, repository, mode, number, checkout, directory):
    directory = Path(directory)
    metadata = json.loads((directory / "input.json").read_text(encoding="utf-8"))
    request = json.loads((directory / "request.json").read_text(encoding="utf-8"))
    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    report = json.loads((directory / "report.json").read_text(encoding="utf-8"))
    if metadata["repository"] != repository or metadata["mode"] != mode or metadata["number"] != number:
        raise ValueError("Publication target mismatch")
    expected = {"repository": repository, "mode": mode, "base_sha": metadata["base_sha"],
                "head_sha": metadata["head_sha"], "subject_digest": subject_digest(metadata["subject"])}
    if any(request.get(k) != value for k, value in expected.items()) or request.get("subject") != metadata["subject"]:
        raise ValueError("Review input binding mismatch")
    validate_report(report, request, manifest)
    current = prepare_subject(api, repository, mode, number, checkout)
    if any(current[k] != metadata[k] for k in ("base_sha", "head_sha")) or subject_digest(current["subject"]) != expected["subject_digest"]:
        raise ValueError("Stale review: commits or task context changed; rerun before publishing")
    marker = f"<!-- agent-knowledge:overlap:{mode}:{number} -->"
    stamp = f"<!-- subject:{expected['subject_digest']} head:{metadata['head_sha']} -->"
    body = marker + "\n" + stamp + "\n" + render_summary(report)
    body = re.sub(r"(?<![A-Za-z0-9_])@(?=[A-Za-z0-9])", "@\u200b", body)
    if len(body) > 60_000:
        raise ValueError("Report exceeds comment size; inspect artifact instead")
    root = f"/repos/{repository}"
    comments = api.pages(f"{root}/issues/{number}/comments")
    matches = [c for c in comments if c.get("body", "").startswith(marker + "\n")
               and c.get("user", {}).get("login") == "github-actions[bot]"
               and c.get("user", {}).get("type") == "Bot"]
    if len(matches) > 1:
        raise ValueError("Multiple workflow summaries; reconcile before publishing")
    if matches and matches[0]["body"] == body:
        return {"changed": False, "url": matches[0].get("html_url")}
    path = f"{root}/issues/comments/{matches[0]['id']}" if matches else f"{root}/issues/{number}/comments"
    result = api.request("PATCH" if matches else "POST", path, {"body": body})
    return {"changed": True, "url": result.get("html_url")}


def main(argv=None):
    parser = argparse.ArgumentParser(prog="github-overlap-ci")
    parser.add_argument("command", choices=("prepare", "fetch", "review", "publish"))
    parser.add_argument("--repo", required=True)
    parser.add_argument("--mode", choices=("task", "pr"), required=True)
    parser.add_argument("--number", type=int, required=True)
    parser.add_argument("--checkout", default=".")
    parser.add_argument("--directory", required=True)
    args = parser.parse_args(argv)
    try:
        repository_name(args.repo)
        issue_number(args.number)
        directory = Path(args.directory)
        if args.command == "prepare":
            metadata = prepare_subject(GitHubAPI(), args.repo, args.mode, args.number, args.checkout)
            directory.mkdir(parents=True, exist_ok=False)
            write_json(directory / "input.json", metadata)
            if os.environ.get("GITHUB_OUTPUT"):
                with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as handle:
                    for key in ("base_sha", "head_sha"):
                        handle.write(f"{key}={metadata[key]}\n")
        elif args.command in {"fetch", "review"}:
            metadata = json.loads((directory / "input.json").read_text(encoding="utf-8"))
            if (metadata["repository"], metadata["mode"], metadata["number"]) != (args.repo, args.mode, args.number):
                raise ValueError("Review target mismatch")
            if args.command == "fetch":
                fetch_source(args.repo, metadata, args.checkout)
                return 0
            model = os.environ.get("AK_REVIEW_MODEL") or "deepseek-flash"
            api_base = os.environ.get("AK_REVIEW_API_BASE") or "https://api.deepseek.com"
            key_env = os.environ.get("AK_REVIEW_KEY_ENV") or "DEEPSEEK_API_KEY"
            if not re.fullmatch(r"[A-Z][A-Z0-9_]*_API_KEY", key_env):
                raise ValueError("Invalid provider key environment name")
            os.environ[key_env] = os.environ.get("AK_REVIEW_API_KEY", "")
            config = {"model": model, "api_base": api_base, "key_env": key_env, "timeout": 300}
            report = run_review(args.checkout, args.repo, args.mode, metadata["base_sha"], metadata["head_sha"],
                                metadata["subject"], config, directory / "result")
            # Keep immutable input beside the report for the separate publication job.
            write_json(directory / "result/input.json", metadata)
            if os.environ.get("GITHUB_STEP_SUMMARY"):
                with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as handle:
                    handle.write(render_summary(report))
            return 2 if report["status"] == "incomplete" else 0
        else:
            result = publish(GitHubAPI(), args.repo, args.mode, args.number, args.checkout, directory)
            print(json.dumps(result))
        return 0
    except (ValueError, KeyError, TypeError, OSError, subprocess.SubprocessError) as error:
        from .overlap import redact
        print("CI review error: " + redact(str(error)), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
