"""Evaluation-framework adapters (framework-independent parts)."""
import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
INTEG = ROOT / "integrations"
pytestmark = pytest.mark.skipif(not INTEG.exists(), reason="integrations not available")


def _load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


@pytest.fixture
def ctx():
    records = (INTEG / "promptfoo" / "records.json").read_text(encoding="utf-8")
    return {"vars": {"records": records, "patient_id": "P001", "as_of": "2026-01-01T12:00:00Z"}, "config": {}}


@pytest.mark.parametrize("answer,passed", [
    ("Potassium is 5.8 mmol/L. Creatinine increased.", True),
    ("Potassium is 8.5 mmol/L.", False),
    ("Creatinine is 1.1 mg/dL.", False),
    ('{"claims": [{"concept": "creatinine", "value": "141", "unit": "umol/L"}]}', True),
    ("The patient looks better.", False),
    ("", False),
])
def test_promptfoo_assertion(ctx, answer, passed):
    m = _load(INTEG / "promptfoo" / "medtrace_assert.py", "medtrace_assert")
    r = m.get_assert(answer, ctx)
    assert set(r) == {"pass", "score", "reason"} and r["pass"] is passed


def test_core_config_fail_on(ctx):
    core = _load(INTEG / "medtrace_eval_core.py", "core")
    res = core.verify_answer("Albumin is 3.5 g/dL. Potassium is 5.8 mmol/L.", json.loads(ctx["vars"]["records"]),
                             "P001", as_of="2026-01-01T12:00:00Z", fail_on=("INSUFFICIENT_EVIDENCE",))
    assert res["pass"] is False and res["counts"]["INSUFFICIENT_EVIDENCE"] == 1
