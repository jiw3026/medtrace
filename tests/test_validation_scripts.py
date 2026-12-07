"""The MIMIC-IV validation pipeline runs end to end on a synthetic file with the MIMIC layout."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
V = ROOT / "validation"
pytestmark = pytest.mark.skipif(not V.exists(), reason="validation scripts not available")


def test_mimic_validation_pipeline_on_synthetic_fixture(tmp_path):
    subprocess.run([sys.executable, str(V / "make_synthetic_mimic_fixture.py"), str(tmp_path / "mimic")], check=True)
    out = subprocess.run([sys.executable, str(V / "validate_mimic_demo.py"), "--data-dir", str(tmp_path / "mimic"),
                          "--out", str(tmp_path / "out"), "--per-category", "15"],
                         capture_output=True, text=True)
    assert out.returncode == 0, out.stderr[-2000:]
    s = json.loads((tmp_path / "out" / "summary.json").read_text())
    assert s["evaluation"]["false_support_count"] == 0
    assert s["evaluation"]["accuracy"] == 1.0
    assert s["compatibility"]["rows"] > 1000
    report = (tmp_path / "out" / "REPORT.md").read_text()
    assert "labevent" not in report.lower().replace("labevents", "")  # aggregate only
