"""Clean installation checks the package instead of leaking an editable source checkout."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import venv

ROOT = Path(__file__).resolve().parents[1]


def test_clean_python_install_exposes_only_focused_cli():
    temporary_root = ROOT / ".local"
    temporary_root.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="install-", dir=temporary_root) as directory:
        workspace = Path(directory)
        stage = workspace / "source"
        stage.mkdir()
        ignore = shutil.ignore_patterns("__pycache__", "*.pyc", "build", "dist", "*.egg-info")
        shutil.copy2(ROOT / "pyproject.toml", stage / "pyproject.toml")
        shutil.copytree(ROOT / "agent_knowledge", stage / "agent_knowledge", ignore=ignore)
        shutil.copytree(ROOT / "packages", stage / "packages", ignore=ignore)
        target = workspace / "installed"
        target.mkdir()
        build_temp = workspace / "t"
        build_temp.mkdir()
        environment = dict(os.environ, TEMP=str(build_temp), TMP=str(build_temp), TMPDIR=str(build_temp))
        result = subprocess.run([sys.executable, "-m", "pip", "install", "--no-index", "--no-deps",
            "--no-build-isolation", "--no-cache-dir", "--target", str(target), str(stage)],
            cwd=workspace, env=environment, capture_output=True, text=True, timeout=120)
        assert result.returncode == 0, result.stderr
        clean = workspace / "venv"
        venv.EnvBuilder(with_pip=False).create(clean)
        interpreter = clean / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        script = """
import importlib.metadata as metadata
import importlib.util
import json
from pathlib import Path
import sys
sys.path.insert(0, sys.argv[1])
entries = {e.name:e.value for e in metadata.distribution('agent-knowledge').entry_points if e.group == 'console_scripts'}
assert entries == {'agent-collab':'agent_knowledge.commands:main'}, entries
for name in ['agent_knowledge.cli','agent_knowledge.github_tasks','agent_knowledge.mcp','agent_knowledge_contracts.mcp','agent_knowledge_github.cli','agent_knowledge_sync.cli','agent_knowledge.overlap_report']:
    assert importlib.util.find_spec(name) is None, name
from agent_knowledge import commands
assert Path(commands.__file__).is_relative_to(Path(sys.argv[1]))
assert commands.main(['--repo','owner/repo','--sync-dir',sys.argv[2],'sync','status']) == 0
"""
        result = subprocess.run([str(interpreter), "-I", "-c", script, str(target), str(workspace / "empty-state")],
                                cwd=workspace, capture_output=True, text=True, timeout=30)
        assert result.returncode == 0, result.stderr
        assert json.loads(result.stdout)["counts"] == {}
        assert not (workspace / "empty-state").exists()
