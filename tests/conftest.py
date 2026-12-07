from __future__ import annotations

import pytest

from medtrace import Auditor, Status

AS_OF = "2026-01-01T12:00:00Z"


def rec(rid, concept, value, unit, t, pid="P1", enc="E1", avail=None, source="lab", **extra):
    d = {"record_id": rid, "patient_id": pid, "encounter_id": enc, "concept": concept,
         "value": value, "unit": unit, "measured_at": t, "available_at": avail, "source": source}
    d.update(extra)
    return d


def val(concept, value, unit, cid="c", **kw):
    d = {"claim_id": cid, "kind": "value", "concept": concept, "value": value, "unit": unit}
    d.update(kw)
    return d


def trend(concept, direction, cid="t", **kw):
    d = {"claim_id": cid, "kind": "trend", "concept": concept, "direction": direction}
    d.update(kw)
    return d


def run(claims, evidence, patient_id="P1", as_of=AS_OF, encounter_id=None, **auditor_kw):
    if isinstance(claims, dict):
        claims = [claims]
    return Auditor(**auditor_kw).verify(claims, evidence, patient_id=patient_id,
                                        encounter_id=encounter_id, as_of=as_of)


def one(claim, evidence, **kw):
    rep = run([claim], evidence, **kw)
    assert len(rep) == 1
    return rep[0]


S = Status


def pytest_configure(config):
    import os

    import medtrace
    expect = os.environ.get("MEDTRACE_EXPECT_SRC")
    if expect and not os.path.realpath(medtrace.__file__).startswith(os.path.realpath(expect)):
        raise pytest.UsageError(f"medtrace imported from {medtrace.__file__}, expected {expect}")
    config.addinivalue_line("markers", "perf: performance tests")
    config.addinivalue_line("markers", "install: installation tests (slow)")


@pytest.fixture
def k_series():
    return [
        rec("k1", "potassium", 4.1, "mmol/L", "2026-01-01T02:00:00Z"),
        rec("k2", "potassium", 5.8, "mmol/L", "2026-01-01T08:00:00Z"),
        rec("k3", "potassium", 6.3, "mmol/L", "2026-01-01T14:00:00Z"),
    ]
