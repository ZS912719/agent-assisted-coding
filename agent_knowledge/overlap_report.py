"""One-purpose MCP sink for a pinned, validated overlap report."""

import argparse
import hashlib
import json
from pathlib import Path

from .coordinator import redact
from .mcp import serve_client
from .overlap import validate_report


def report_schema():
    string = {"type": "string"}
    evidence = {"type": "object", "additionalProperties": False,
        "properties": {"side": {"type": "string", "enum": ["base", "head"]},
                       "path": string, "line": {"type": "integer", "minimum": 1}},
        "required": ["side", "path", "line"]}
    finding = {"type": "object", "additionalProperties": False, "properties": {
        "title": string, "shared_behavior": string, "differences": string,
        "recommendation": {"type": "string", "enum": ["reuse", "extend", "keep_separate", "needs_review"]},
        "evidence": {"type": "array", "items": evidence, "minItems": 1},
        "related_urls": {"type": "array", "items": string}},
        "required": ["title", "shared_behavior", "differences", "recommendation", "evidence"]}
    properties = {"schema_version": {"type": "integer", "enum": [1]}, "repository": string,
        "mode": {"type": "string", "enum": ["task", "pr"]}, "base_sha": string, "head_sha": string,
        "subject_digest": string, "status": {"type": "string", "enum": ["possible_overlap", "no_overlap_found", "incomplete"]},
        "summary": string, "checked_scope": {"type": "array", "items": string},
        "limitations": {"type": "array", "items": string}, "findings": {"type": "array", "items": finding}}
    return {"type": "object", "properties": properties, "required": list(properties), "additionalProperties": False}


class ReportTools:
    def __init__(self, request, manifest, output):
        self.request = request
        self.manifest = manifest
        self.output = Path(output)

    def schemas(self):
        return [{"name": "submit_report", "description": "Finalize this review: validate and store exactly one report for the pinned request. Call once after inspecting evidence, then end the session. No code or arbitrary paths can be written.",
                 "inputSchema": {"type": "object", "properties": {"report": report_schema()},
                                 "required": ["report"], "additionalProperties": False}}]

    def call(self, name, arguments):
        if name != "submit_report" or not isinstance(arguments, dict) or set(arguments) != {"report"}:
            raise ValueError("Only submit_report(report) is available")
        report = json.loads(redact(json.dumps(arguments["report"], ensure_ascii=False)))
        report = validate_report(report, self.request, self.manifest)
        if set(report) - set(report_schema()["properties"]):
            raise ValueError("Unknown report fields")
        canonical = json.dumps(report, sort_keys=True, ensure_ascii=False, allow_nan=False)
        if self.output.exists():
            existing = json.dumps(json.loads(self.output.read_text(encoding="utf-8")), sort_keys=True, ensure_ascii=False, allow_nan=False)
            if existing != canonical:
                raise ValueError("A different report was already accepted; start a new review explicitly")
        else:
            with self.output.open("x", encoding="utf-8") as handle:
                handle.write(canonical)
        return {"accepted": True, "status": report["status"],
                "digest": hashlib.sha256(canonical.encode()).hexdigest(), "next_action": "End the review session."}


def main(argv=None):
    parser = argparse.ArgumentParser(prog="overlap-report-mcp")
    parser.add_argument("--request", required=True)
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args(argv)
    request_path, manifest_path, output_path = map(lambda value: Path(value).resolve(),
                                                 (args.request, args.manifest, args.output))
    if not request_path.parent == manifest_path.parent == output_path.parent or output_path.name != "accepted-report.json":
        parser.error("The report sink must use the pinned workspace and accepted-report.json")
    client = ReportTools(json.loads(request_path.read_text(encoding="utf-8")),
                         json.loads(manifest_path.read_text(encoding="utf-8")), output_path)
    serve_client(client, "Submit only the final report for this pinned review. No execution, publication or arbitrary writes are provided.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
