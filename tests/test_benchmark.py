"""MedTrace-Bench: deterministic, independent of MedTrace, invariants hold, MedTrace never falsely supports."""
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
B = ROOT / "benchmark"
pytestmark = pytest.mark.skipif(not B.exists(), reason="benchmark not available")


def test_builder_does_not_import_medtrace():
    src = (B / "build_bench.py").read_text(encoding="utf-8") + (B / "check_bench.py").read_text(encoding="utf-8")
    assert not re.search(r"^\s*(import|from)\s+medtrace", src, re.M)


def test_build_is_deterministic_and_matches_committed_file(tmp_path):
    subprocess.run([sys.executable, str(B / "build_bench.py"), "--out", str(tmp_path)], check=True, capture_output=True)
    new = (tmp_path / "medtrace_bench_v0.1.jsonl").read_bytes()
    committed = (B / "data" / "medtrace_bench_v0.1.jsonl").read_bytes()
    assert hashlib.sha256(new).hexdigest() == hashlib.sha256(committed).hexdigest()


def test_invariants_and_evaluation(tmp_path):
    assert subprocess.run([sys.executable, str(B / "check_bench.py")], capture_output=True).returncode == 0
    out = subprocess.run([sys.executable, str(B / "evaluate.py"), "--out", str(tmp_path)], capture_output=True,
                         text=True)
    assert out.returncode == 0, out.stderr
    res = json.loads((tmp_path / "results.json").read_text())
    assert res["cases"] == 1000
    assert res["false_support_count"] == 0
