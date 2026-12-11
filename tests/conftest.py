"""Source-checkout test paths; installed utilities use normal package discovery."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
for relative in ("packages/shared-contracts", "packages/github-collaboration", "packages/sync-coordinator"):
    sys.path.insert(0, str(ROOT / relative))
