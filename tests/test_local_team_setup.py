"""Focused standard-library checks for source pinning and real MCP input shapes."""

import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from agent_knowledge.knowledge import KnowledgeRepo
from scripts.setup_local_team import ROOT, setup


class LocalTeamSetupTests(unittest.TestCase):
    def fixture(self, root):
        source = root / "fixture"
        source.mkdir()
        definitions = json.loads((ROOT / "examples/opt-population/knowledge.json").read_text(encoding="utf-8"))
        for name in {name for item in definitions for name in item["source_paths"]}:
            file = source / name
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_text("Synthetic fixture for testing setup, not actual project evidence.\n", encoding="utf-8")
        def git(*args):
            return subprocess.run(["git", "-C", str(source), *args], capture_output=True, check=True).stdout
        git("init", "--initial-branch=main")
        git("add", ".")
        git("-c", "user.name=Fixture", "-c", "user.email=fixture@localhost", "commit", "-m", "test: initialize fixture")
        return source, git("rev-parse", "HEAD").decode().strip()

    def test_new_revision_is_not_published_without_seed_review(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source, _ = self.fixture(root)
            with self.assertRaisesRegex(ValueError, "Source revision changed"):
                setup(source, root / "session", publish_seed=True)
            self.assertFalse((root / "session/state.sqlite").exists())

    def test_local_seed_is_published_and_config_pins_the_same_state(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source, commit = self.fixture(root)
            with patch("scripts.setup_local_team.EXPECTED_SOURCE_COMMIT", commit):
                session = setup(source, root / "session", publish_seed=True)
            self.assertTrue(session["seed_published"])
            self.assertEqual(len(session["tasks"]), 3)
            self.assertEqual(set(KnowledgeRepo(session["knowledge_repository"]).documents(session["knowledge_commit"])), set(session["required_ids"]))
            configuration = json.loads((root / "session/mcp-config.json").read_text(encoding="utf-8"))["mcpServers"]["opt-team-knowledge"]
            self.assertEqual(configuration["env"]["AK_DATABASE_URL"], session["state"])
            for role in ["antigravity", "deepseek"]:
                prompt = (root / f"session/{role}-prompt.md").read_text(encoding="utf-8")
                self.assertNotIn("{{", prompt)
                self.assertIn(commit, prompt)
            with self.assertRaisesRegex(ValueError, "existing session"):
                setup(source, root / "session", publish_seed=True)

    def test_draft_seed_is_not_visible_as_accepted_knowledge(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source, commit = self.fixture(root)
            with patch("scripts.setup_local_team.EXPECTED_SOURCE_COMMIT", commit):
                session = setup(source, root / "session")
            self.assertFalse(session["seed_published"])
            self.assertEqual(KnowledgeRepo(session["knowledge_repository"]).documents(session["knowledge_commit"]), {})
            self.assertEqual(session["tasks"], {})


if __name__ == "__main__":
    unittest.main()
