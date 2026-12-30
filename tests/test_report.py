"""The published table must match the raw results, so a number in the README can always be traced."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parents[1]


def test_published_results_can_be_regenerated(tmp_path):
    out = tmp_path / "final.md"
    subprocess.run([sys.executable, str(ROOT / "tools/report.py"), str(ROOT / "results/final.jsonl"), str(out)],
                   check=True, capture_output=True)
    assert out.read_text().split() == (ROOT / "results/final.md").read_text().split()
