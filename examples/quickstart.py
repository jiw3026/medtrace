"""Quickstart with your own (here: synthetic) data. Run: python examples/quickstart.py"""
from medtrace import Auditor

evidence = [
    {"record_id": "lab-1", "patient_id": "P001", "encounter_id": "E1", "concept": "potassium", "value": 4.1,
     "unit": "mmol/L", "measured_at": "2026-01-01T02:00:00Z", "available_at": "2026-01-01T02:45:00Z",
     "source": "lab"},
    {"record_id": "lab-2", "patient_id": "P001", "encounter_id": "E1", "concept": "potassium", "value": 5.8,
     "unit": "mmol/L", "measured_at": "2026-01-01T08:00:00Z", "available_at": "2026-01-01T08:40:00Z",
     "source": "lab"},
    {"record_id": "lab-3", "patient_id": "P001", "encounter_id": "E1", "concept": "creatinine", "value": 1.1,
     "unit": "mg/dL", "measured_at": "2025-12-31T06:00:00Z", "source": "lab"},
    {"record_id": "lab-4", "patient_id": "P001", "encounter_id": "E1", "concept": "creatinine", "value": 1.6,
     "unit": "mg/dL", "measured_at": "2026-01-01T06:00:00Z", "source": "lab"},
]

claims = [
    {"claim_id": "k-latest", "concept": "potassium", "value": 5.8, "unit": "mEq/L"},
    {"claim_id": "k-early", "concept": "potassium", "value": 4.1, "unit": "mmol/L",
     "observed_at": "2026-01-01T02:00:00Z"},
    {"claim_id": "cr-trend", "kind": "trend", "concept": "creatinine", "direction": "decreasing"},
    {"claim_id": "cr-umol", "concept": "creatinine", "value": 141, "unit": "umol/L"},
    {"claim_id": "na", "concept": "sodium", "value": 140, "unit": "mmol/L"},
    "Creatinine increased",
]

report = Auditor().verify(claims, evidence, patient_id="P001", encounter_id="E1", as_of="2026-01-01T12:00:00Z")
report.summary()
report.to_html("quickstart_report.html")
print("\nwrote quickstart_report.html")
