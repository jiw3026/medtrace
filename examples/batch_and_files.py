"""Batch verification from files with a column mapping. Run: python examples/batch_and_files.py"""
import csv
import json
import tempfile
from pathlib import Path

from medtrace import Auditor, load_claims, load_evidence

tmp = Path(tempfile.mkdtemp())
rows = [
    ("1", "1001", "A1", "Sodium", "138", "mEq/L", "2026-01-01 08:00:00", "2026-01-01 08:30:00"),
    ("2", "1001", "A1", "Sodium", "131", "mEq/L", "2026-01-02 08:00:00", "2026-01-02 08:30:00"),
    ("3", "1002", "A7", "Hemoglobin", "8.9", "g/dL", "2026-01-01 09:00:00", "2026-01-01 09:20:00"),
]
with open(tmp / "labs.csv", "w", newline="", encoding="utf-8") as fh:
    w = csv.writer(fh)
    w.writerow(["id", "subject", "admission", "test", "result", "uom", "collected", "resulted"])
    w.writerows(rows)
(tmp / "claims.json").write_text(json.dumps([
    {"claim_id": "s1", "patient_id": "1001", "concept": "sodium", "value": 131, "unit": "mmol/L"},
    {"claim_id": "s2", "patient_id": "1001", "kind": "trend", "concept": "sodium", "direction": "decreasing"},
    {"claim_id": "h1", "patient_id": "1002", "concept": "hemoglobin", "value": 89, "unit": "g/L"},
]), encoding="utf-8")

evidence = load_evidence(tmp / "labs.csv", field_map={
    "id": "record_id", "subject": "patient_id", "admission": "encounter_id", "test": "concept",
    "result": "value", "uom": "unit", "collected": "measured_at", "resulted": "available_at"})
claims = load_claims(tmp / "claims.json")

# patient_id=None -> each claim carries its own patient (batch in one report)
report = Auditor(assume_timezone="UTC").verify(claims, evidence, as_of="2026-01-03T00:00:00Z")
report.summary()
report.to_json(tmp / "report.json")
print(f"\nwrote {tmp / 'report.json'}")
