"""MCP schemas must describe the structured inputs accepted by the service."""

from pathlib import Path
import tempfile
import unittest

from agent_knowledge.client import Client
from agent_knowledge.service import Identity, Service
from agent_knowledge.store import RecordStore


class ClientSchemaTests(unittest.TestCase):
    def test_evidence_schema_matches_real_arguments(self):
        with tempfile.TemporaryDirectory() as folder:
            service = Service(RecordStore(Path(folder) / "state.sqlite"), Identity("tester"))
            schema = next(item for item in Client(service, agent=True).schemas() if item["name"] == "evidence")["inputSchema"]
            self.assertEqual(schema["properties"]["reference"]["type"], "object")
            self.assertEqual(schema["properties"]["limitations"], {"type": "array", "items": {"type": "string"}})

    def test_mailbox_run_role_schema_is_non_nullable_and_optional(self):
        with tempfile.TemporaryDirectory() as folder:
            service = Service(RecordStore(Path(folder) / "state.sqlite"), Identity("tester"))
            schemas = {item["name"]: item["inputSchema"] for item in Client(service, agent=True).schemas()}
            self.assertEqual(len(schemas), 28)
            role = {"type": "string", "enum": ["antigravity", "claude", "codex", "deepseek", "opencode"]}
            run_schema = schemas["list_mailbox_runs"]
            self.assertEqual(run_schema["properties"]["recipient_role"], role)
            self.assertEqual(run_schema["required"], ["space_id"])
            mailbox_schema = schemas["list_mailbox"]
            self.assertEqual(mailbox_schema["properties"]["recipient_role"], role)
            self.assertIn("recipient_role", mailbox_schema["required"])


if __name__ == "__main__":
    unittest.main()
