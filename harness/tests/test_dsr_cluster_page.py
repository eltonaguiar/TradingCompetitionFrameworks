"""The published DSR cluster page must match the committed hub.

docs/dsr_cluster_neff.html is a derived artifact: every figure is a copy of
family_results.json. When the hub moves and the page is not rebuilt, the page
silently shows old numbers - this pins them together.
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_the_page_is_current_with_the_hub():
    proc = subprocess.run([sys.executable, str(ROOT / "scripts" / "build_dsr_cluster_neff.py"), "--check"],
                          cwd=ROOT, capture_output=True, text=True)
    assert proc.returncode == 0, (proc.stdout + proc.stderr).strip()
