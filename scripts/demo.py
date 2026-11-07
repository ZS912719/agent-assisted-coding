"""Create a synthetic, entirely local end-to-end workspace."""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from agent_knowledge.host import OllamaHost
from agent_knowledge.knowledge import KnowledgeRepo
from agent_knowledge.service import Identity, Service, now
from agent_knowledge.store import RecordStore


def run(destination, model=None):
    destination = Path(destination).resolve()
    destination.mkdir(parents=True, exist_ok=False)
    service = Service(RecordStore(destination / "state.sqlite"), Identity.local(operator=True, adapter=True))
    name = service.identity.name
    space = service.create_space("demo", str(destination / "knowledge.git"), "demo-team", "demo-project")
    task = service.start_task("demo", "Validate synthetic knowledge lifecycle")
    evidence = service.evidence("demo", "Synthetic check returned 42", {"repository": "synthetic-fixture", "commit": "a" * 40, "path": "checks/example.py", "sha256": "b" * 64}, "Demonstration only; not an actual application claim", ["Synthetic data"])
    document = {"id": "demo-rule", "type": "observation", "body": "The synthetic fixture returns 42. The verification marker is AMBER-42.", "scope": {"team": "demo-team", "project": "demo-project", "visibility": "shared", "access": [name], "level": "project", "conditions": {}}, "source": {"repository": "synthetic-fixture", "branch": "main", "commit": "a" * 40, "paths": ["checks/example.py"], "implementation_version": "fixture-v1"}, "evidence": [evidence["id"]], "limitations": ["Synthetic demonstration only"], "created_at": now(), "modified_at": now(), "reviewed_at": None, "relations": [], "validity": "valid"}
    proposal = service.propose("demo", space["accepted_head"], [{"action": "upsert", "path": "observations/fixture.md", "document": document}], "Demonstrate a reviewed local publication")
    # This demo is an explicitly approved synthetic policy, not human authentication.
    proposal = service.review(proposal["id"], proposal["version"], proposal["approval_digest"], "approve", "Synthetic demonstration policy only; automated OS operator review")
    proposal = service.grant(proposal["id"], proposal["version"])
    attempt = service.publish(proposal["id"], "demo-local-publication")
    offer = service.announce(task["id"], task["epoch"], {"repository": "synthetic-fixture", "commit": "a" * 40}, {}, required_ids=["demo-rule"])
    host_result = None
    if model:
        host_result = OllamaHost(service).chat(offer["id"], model, "Reply with only the verification marker from the reference data.")
    service.update_task(task["id"], task["version"], "delivered", "Synthetic local publication verified; offer prepared" + ("; actual Ollama request recorded" if model else "; no model request made"))
    report = {"state": str(destination / "state.sqlite"), "task_id": task["id"], "knowledge_commit": proposal["candidate"], "offer_id": offer["id"], "publication": attempt, "host": host_result, "synthetic_only": True}
    (destination / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--destination", default=".local/demo")
    parser.add_argument("--model", help="Optional installed Ollama model; no models are downloaded")
    args = parser.parse_args()
    run(args.destination, args.model)
