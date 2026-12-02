"""Provision a pinned, locally reviewed knowledge baseline for a read-only team audit."""

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
EXPECTED_SOURCE_COMMIT = "c4e7648039190825f0a8a2db2c8ed1c0b35d4747"
sys.path.insert(0, str(ROOT))

from agent_knowledge.knowledge import KnowledgeRepo
from agent_knowledge.service import Identity, Service, now
from agent_knowledge.store import RecordStore


def git(source, *args):
    result = subprocess.run(["git", "-c", "core.longpaths=true", "-C", str(source), *args], capture_output=True, check=True)
    return result.stdout


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def capture(source, snapshot):
    commit = git(source, "rev-parse", "HEAD").decode().strip()
    branch = git(source, "branch", "--show-current").decode().strip()
    if git(source, "status", "--porcelain"):
        raise ValueError("Source worktree must be clean before pinning the audit snapshot")
    files = {}
    for entry in git(source, "ls-tree", "-rz", commit).split(b"\0"):
        if not entry:
            continue
        metadata, raw_path = entry.split(b"\t", 1)
        name = raw_path.decode("utf-8")
        relative = PurePosixPath(name)
        if relative.suffix not in {".py", ".md", ".txt", ".csv", ".json"}:
            continue
        if relative.is_absolute() or ".." in relative.parts or "\\" in name or ":" in name:
            raise ValueError("Unsafe source snapshot path")
        if metadata.split()[0] not in {b"100644", b"100755"}:
            raise ValueError("Audit snapshots accept regular source files only")
        content = git(source, "cat-file", "blob", f"{commit}:{name}")
        target = snapshot.joinpath(*relative.parts)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
        files[name] = {"sha256": hashlib.sha256(content).hexdigest(), "bytes": len(content)}
    if git(source, "rev-parse", "HEAD").decode().strip() != commit or git(source, "status", "--porcelain"):
        raise ValueError("Source changed during capture; start a new session")
    return {"repository": str(source), "commit": commit, "branch": branch, "files": files}


def check_project(snapshot, destination):
    commands = {
        "unittest": [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"],
        "validate": [sys.executable, "-m", "synthpop", "validate", "--population", "results/final/population.csv", "--out", str(destination / "revalidation")],
    }
    results = {}
    for name, command in commands.items():
        run = subprocess.run(command, cwd=snapshot, env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}, capture_output=True, text=True, timeout=60)
        log = destination / f"{name}.log"
        log.write_text(json.dumps({"command": command, "exit_code": run.returncode, "stdout": run.stdout, "stderr": run.stderr}, ensure_ascii=False, indent=2), encoding="utf-8")
        results[name] = {"exit_code": run.returncode, "log": str(log), "sha256": hashlib.sha256(log.read_bytes()).hexdigest()}
        if run.returncode:
            raise ValueError(f"Project check failed; inspect {log}")
    return results


def setup(source, destination, publish_seed=False, run_checks=False):
    source, destination = Path(source).resolve(), Path(destination).resolve()
    if source == destination or source in destination.parents or destination in source.parents:
        raise ValueError("Session must be separate from the source repository")
    if destination.exists():
        raise ValueError("Refusing an existing session destination; choose a new directory")
    node = shutil.which("node")
    if not node:
        raise ValueError("Node.js is required for the npm MCP launcher")
    destination.mkdir(parents=True)
    snapshot = destination / "source"
    snapshot.mkdir()
    provenance = capture(source, snapshot)
    if provenance["commit"] != EXPECTED_SOURCE_COMMIT:
        raise ValueError("Source revision changed; inspect and update the seed knowledge before publishing a new baseline")
    definitions = json.loads((ROOT / "examples/opt-population/knowledge.json").read_text(encoding="utf-8"))
    missing = {name for entry in definitions for name in entry["source_paths"]} - provenance["files"].keys()
    if missing:
        raise ValueError(f"Source does not match the opt-population fixture: missing {sorted(missing)}")
    checks = check_project(snapshot, destination) if run_checks else {}
    state, repository = destination / "state.sqlite", destination / "knowledge.git"
    service = Service(RecordStore(state), Identity.local(operator=True))
    space_id = "opt-population-reconstruct"
    space = service.create_space(space_id, str(repository), "local-collaboration-test", space_id)
    evidence = {}
    for name in sorted({name for entry in definitions for name in entry["source_paths"]}):
        evidence[name] = service.evidence(
            space_id, f"Inspected committed source: {name}",
            {"repository": str(source), "commit": provenance["commit"], "path": name, "sha256": provenance["files"][name]["sha256"]},
            "Pinned Git blob captured and inspected; source/report evidence, not a claim that historical experiments were rerun",
            ["Static inspection at the pinned commit; model understanding and global optimality are not established"],
        )["id"]
    changes = []
    for entry in definitions:
        document = {
            "id": entry["id"], "type": "decision" if entry["id"] == "opt-team-test-protocol" else "observation", "body": entry["body"],
            "scope": {"team": space["team"], "project": space_id, "visibility": "shared", "access": [service.identity.name], "level": "project", "conditions": {"commit": provenance["commit"]}},
            "source": {"repository": str(source), "branch": provenance["branch"], "commit": provenance["commit"], "paths": entry["source_paths"], "implementation_version": provenance["commit"]},
            "evidence": [evidence[name] for name in entry["source_paths"]],
            "limitations": ["Local test baseline; operator-authorized seed, not an independent human review", "Historical recorded metrics are not a fresh solver benchmark"],
            "created_at": now(), "modified_at": now(), "reviewed_at": None, "relations": [], "validity": "valid",
        }
        changes.append({"action": "upsert", "path": entry["path"], "document": document})
    proposal = service.propose(space_id, space["accepted_head"], changes, "Initialize the user-authorized local collaboration test from inspected source blobs", "opt-seed")
    write_json(destination / "seed-review.json", service.review_packet(proposal["id"]))
    if publish_seed:
        proposal = service.review(proposal["id"], proposal["version"], proposal["approval_digest"], "approve", "Operator-authorized local seed from inspected committed sources; not independent human authentication")
        proposal = service.grant(proposal["id"], proposal["version"], target="local")
        service.publish(proposal["id"], "opt-seed-local-publication")
    commit = service.space(space_id)["accepted_head"]
    entry = {"command": node, "args": [str(ROOT / "bin/ak.cjs"), "--state", str(state), "mcp"], "env": {"AK_PYTHON": sys.executable, "AK_DATABASE_URL": str(state)}, "cwd": str(snapshot)}
    write_json(destination / "mcp-config.json", {"mcpServers": {"opt-team-knowledge": entry}})
    write_json(destination / "deepseek-entry.json", {"id": "mcp-opt-team-knowledge", "name": "@deepseek-ai/dsh-mcp-client", "config": {"serverName": "opt-team-knowledge", "transport": "stdio", **entry}})
    session = {
        "space_id": space_id, "os_identity": service.identity.name, "source": str(source), "snapshot": str(snapshot),
        "source_commit": provenance["commit"], "source_branch": provenance["branch"], "state": str(state),
        "knowledge_repository": str(repository), "knowledge_commit": commit, "seed_published": publish_seed,
        "required_ids": [item["id"] for item in definitions], "checks": checks, "tasks": {},
    }
    if publish_seed:
        for role, title in {"coordinator": "Coordinate local team knowledge audit", "antigravity": "Audit solver invariants and exact completion", "deepseek": "Independently verify CSV and result contracts"}.items():
            task = service.start_task(space_id, title, f"opt-{role}-audit")
            offer = service.announce(task["id"], task["epoch"], {"repository": str(source), "commit": provenance["commit"]}, {}, required_ids=session["required_ids"])
            session["tasks"][role] = {"task_id": task["id"], "epoch": task["epoch"], "offer_id": offer["id"], "manifest_digest": offer["manifest_digest"]}
        for role in ["antigravity", "deepseek"]:
            context = {**session, **session["tasks"][role], "role": role, "session_file": str(destination / "session.json"), "output": str(destination / f"{role}-result.json"), "python": sys.executable, "source_json": json.dumps(str(source))}
            common = (ROOT / "examples/opt-population/common-prompt.md").read_text(encoding="utf-8")
            prompt = (ROOT / f"examples/opt-population/{role}-prompt.md").read_text(encoding="utf-8") + "\n" + common
            for key, value in context.items():
                prompt = prompt.replace("{{" + key + "}}", json.dumps(value, ensure_ascii=False) if not isinstance(value, str) else value)
            (destination / f"{role}-prompt.md").write_text(prompt, encoding="utf-8")
    write_json(destination / "source-manifest.json", provenance)
    write_json(destination / "session.json", session)
    return session


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True)
    parser.add_argument("--destination", default=".local/opt-population-team")
    parser.add_argument("--publish-seed", action="store_true", help="Explicitly authorize local baseline review and publication; never remote")
    parser.add_argument("--check-project", action="store_true", help="Run short unittests and saved CSV validation in the captured snapshot")
    args = parser.parse_args()
    session = setup(args.source, args.destination, args.publish_seed, args.check_project)
    print(json.dumps(session, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
