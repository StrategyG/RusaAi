# Smoke test lokal tanpa server: struktur dan planner.
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from rusa_ai.brain import RusaBrain


def test_plan():
    steps = RusaBrain(client=object()).plan("uji")
    assert len(steps) >= 3
    assert any("verity_health" in s for s in steps)


def test_files_exist():
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for rel in ["README.md", "ARCHITECTURE.md", "verity_mcp/server.py", "rusa_ai/brain.py", "mcp.json"]:
        assert os.path.exists(os.path.join(root, rel)), rel
