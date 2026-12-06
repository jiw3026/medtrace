"""Performance smoke tests (CPU only). Thresholds are generous to avoid flaky CI."""
import time
from datetime import datetime, timedelta, timezone

import pytest

from medtrace import Auditor

pytestmark = pytest.mark.perf
T0 = datetime(2025, 12, 1, tzinfo=timezone.utc)
CONCEPTS = ["potassium", "sodium", "creatinine", "glucose", "hemoglobin", "lactate", "wbc", "platelets"]
UNITS = {"potassium": "mmol/L", "sodium": "mmol/L", "creatinine": "mg/dL", "glucose": "mg/dL",
         "hemoglobin": "g/dL", "lactate": "mmol/L", "wbc": "10^9/L", "platelets": "10^9/L"}


def make(n_patients, per_concept):
    ev = []
    for p in range(n_patients):
        for c in CONCEPTS:
            for k in range(per_concept):
                t = T0 + timedelta(hours=6 * k)
                ev.append({"record_id": f"{p}-{c}-{k}", "patient_id": f"P{p}", "encounter_id": "E1", "concept": c,
                           "value": round(1 + (k % 7) * 0.3, 1), "unit": UNITS[c],
                           "measured_at": t.isoformat()})
    return ev


def test_large_batch_throughput():
    ev = make(200, 50)  # 80,000 records
    claims = []
    for p in range(200):
        for c in CONCEPTS:
            claims.append({"patient_id": f"P{p}", "concept": c, "value": 1.3, "unit": UNITS[c]})
            claims.append({"patient_id": f"P{p}", "kind": "trend", "concept": c, "direction": "increasing"})
    aud = Auditor()
    t0 = time.perf_counter()
    idx = aud.index(ev)
    t1 = time.perf_counter()
    rep = aud.verify(claims, idx, as_of="2026-02-01T00:00:00Z")
    t2 = time.perf_counter()
    assert len(rep) == 3200
    print(f"\nindex {len(ev)} records: {t1 - t0:.2f}s; verify {len(claims)} claims: {t2 - t1:.2f}s "
          f"({len(claims) / (t2 - t1):.0f} claims/s)")
    assert t1 - t0 < 30 and t2 - t1 < 60
