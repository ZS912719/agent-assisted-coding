"""Small repeatable lexical retrieval baseline; not a general quality benchmark."""

import argparse
import json
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from agent_knowledge.service import Identity, Service
from agent_knowledge.store import RecordStore


def evaluate(directory):
    directory = Path(directory)
    report = json.loads((directory / "report.json").read_text(encoding="utf-8"))
    service = Service(RecordStore(report["state"]), Identity.local())
    questions = [("fixture", {"demo-rule"}), ('"AMBER-42"', {"demo-rule"}), ("nonexistentconcept", set())]
    durations, results = [], []
    for query, expected in questions:
        for repeat in range(3):
            start = time.perf_counter()
            found = service.search("demo", report["knowledge_commit"], query)
            durations.append((time.perf_counter() - start) * 1000)
        ids = {item["document"]["id"] for item in found}
        results.append({"query": query, "expected": sorted(expected), "actual": sorted(ids), "missed": sorted(expected - ids), "unexpected": sorted(ids - expected), "stale_results": sum(item["effective_validity"] != "valid" for item in found), "context_bytes": sum(item["bytes"] for item in found)})
    output = {"dataset": "synthetic single-document smoke baseline", "questions": results, "latency_ms_median": statistics.median(durations), "latency_ms_max": max(durations), "query_count": len(durations), "limitations": ["No semantic recall or Chinese tokenization benchmark", "Exact committed document bytes, not token estimates", "Includes authorization and index rebuild cost", "Stale invalidation tested separately in integration tests"]}
    (directory / "evaluation.json").write_text(json.dumps(output, indent=2), encoding="utf-8")
    print(json.dumps(output, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory")
    evaluate(parser.parse_args().directory)
