"""Human-reviewable validation cases: clinical scenario -> expected status -> actual status.

Regenerates docs/validation-cases.md. Exit code 1 if any actual status differs from the expected one.
Usage: python scripts/validation_cases.py [--write]
"""
from __future__ import annotations

import sys
from pathlib import Path

from medtrace import Auditor

AS_OF = "2026-01-01T12:00:00Z"


def r(rid, concept, value, unit, t, pid="P1", enc="E1", avail=None, **kw):
    d = dict(record_id=rid, patient_id=pid, encounter_id=enc, concept=concept, value=value, unit=unit,
             measured_at=f"2026-01-01T{t}:00Z" if len(t) == 5 else t, available_at=avail)
    d.update(kw)
    return d


def c(concept, value=None, unit=None, **kw):
    d = dict(concept=concept, value=value, unit=unit)
    d.update(kw)
    return d


CASES = [
    # (scenario, claim description, claim, evidence, expected, extra verify kwargs)
    ("Latest potassium matches", "K 5.8 mmol/L", c("potassium", 5.8, "mmol/L"),
     [r("a", "potassium", 4.1, "mmol/L", "02:00"), r("b", "potassium", 5.8, "mmol/L", "08:00")], "SUPPORTED", {}),
    ("Claim repeats an outdated value", "K 4.1 mmol/L", c("potassium", 4.1, "mmol/L"),
     [r("a", "potassium", 4.1, "mmol/L", "02:00"), r("b", "potassium", 5.8, "mmol/L", "08:00")], "CONTRADICTED", {}),
    ("Glucose in another unit", "glucose 5.5 mmol/L", c("glucose", 5.5, "mmol/L"),
     [r("a", "glucose", 99, "mg/dL", "07:00")], "SUPPORTED", {}),
    ("Creatinine in umol/L", "Cr 141 umol/L", c("creatinine", 141, "umol/L"),
     [r("a", "creatinine", 1.6, "mg/dL", "07:00")], "SUPPORTED", {}),
    ("Calcium mEq/L vs mmol/L (valence 2)", "Ca 5.0 mEq/L", c("calcium", 5.0, "mEq/L"),
     [r("a", "calcium", 2.5, "mmol/L", "07:00")], "SUPPORTED", {}),
    ("Rounded claim", "K 5.8 (record 5.83)", c("potassium", 5.8, "mmol/L"),
     [r("a", "potassium", 5.83, "mmol/L", "08:00")], "SUPPORTED", {}),
    ("Claim rounds differently", "K 5.8 (record 5.86)", c("potassium", 5.8, "mmol/L"),
     [r("a", "potassium", 5.86, "mmol/L", "08:00")], "CONTRADICTED", {}),
    ("Value only in another patient's chart", "K 3.2 mmol/L", c("potassium", 3.2, "mmol/L"),
     [r("x", "potassium", 3.2, "mmol/L", "08:00", pid="P2")], "INSUFFICIENT_EVIDENCE", {}),
    ("Value from a previous admission", "Hb 13.5 g/dL (current admission E1)", c("hemoglobin", 13.5, "g/dL"),
     [r("old", "hemoglobin", 13.5, "g/dL", "2025-06-01T10:00:00Z", enc="E0"),
      r("cur", "hemoglobin", 9.8, "g/dL", "05:00")], "CONTRADICTED", {"encounter_id": "E1"}),
    ("Result reported after the answer time", "lactate 2.4 (drawn 11:30, reported 12:20)",
     c("lactate", 2.4, "mmol/L"),
     [r("a", "lactate", 2.4, "mmol/L", "11:30", avail="2026-01-01T12:20:00Z")], "CONTRADICTED", {}),
    ("Availability time missing (default policy)", "K 5.8 (measured 09:00, availability unknown, as_of 10:00)",
     c("potassium", 5.8, "mmol/L"),
     [r("a", "potassium", 4.0, "mmol/L", "08:00", avail="2026-01-01T08:30:00Z"),
      r("b", "potassium", 5.8, "mmol/L", "09:00")], "SUPPORTED", {"as_of": "2026-01-01T10:00:00Z"}),
    ("Availability time missing (strict policy)", "same, availability_policy='strict'", c("potassium", 5.8, "mmol/L"),
     [r("a", "potassium", 4.0, "mmol/L", "08:00", avail="2026-01-01T08:30:00Z"),
      r("b", "potassium", 5.8, "mmol/L", "09:00")], "INSUFFICIENT_EVIDENCE",
     {"as_of": "2026-01-01T10:00:00Z", "_auditor": {"availability_policy": "strict"}}),
    ("Result reported exactly at the answer time", "lactate 2.4 (reported 12:00)", c("lactate", 2.4, "mmol/L"),
     [r("a", "lactate", 2.4, "mmol/L", "11:30", avail=AS_OF)], "SUPPORTED", {}),
    ("Right value, wrong time", "K 5.8 at 05:00 (measured 08:00)",
     c("potassium", 5.8, "mmol/L", observed_at="2026-01-01T05:00:00Z"),
     [r("a", "potassium", 5.8, "mmol/L", "08:00")], "INSUFFICIENT_EVIDENCE", {}),
    ("No record for the test", "albumin 3.5 g/dL", c("albumin", 3.5, "g/dL"),
     [r("a", "potassium", 5.8, "mmol/L", "08:00")], "INSUFFICIENT_EVIDENCE", {}),
    ("Troponin I claim, only troponin T recorded", "TnI 15 ng/L", c("troponin i", 15, "ng/L"),
     [r("a", "troponin t", 15, "ng/L", "08:00")], "INSUFFICIENT_EVIDENCE", {}),
    ("Lab and point-of-care disagree", "Na 138 (lab 138, POC 141 same time)", c("sodium", 138, "mmol/L"),
     [r("a", "sodium", 138, "mmol/L", "08:00"), r("b", "sodium", 141, "mmol/L", "08:00", source="poc")],
     "CONFLICTING_EVIDENCE", {}),
    ("Newest result has a unit typo", "K 4.0 (newer K 6.5 'mEq')", c("potassium", 4.0, "mmol/L"),
     [r("a", "potassium", 4.0, "mmol/L", "06:00"), r("b", "potassium", 6.5, "mEq", "10:00")],
     "INSUFFICIENT_EVIDENCE", {}),
    ("Claim unit not supported by the potassium concept definition", "K 5.8 U/L", c("potassium", 5.8, "U/L"),
     [r("a", "potassium", 5.8, "mmol/L", "08:00")], "NOT_VERIFIABLE", {}),
    ("Potassium in mass units (39.098 g/mol)", "K 22.7 mg/dL (record 5.8 mmol/L)", c("potassium", 22.7, "mg/dL"),
     [r("a", "potassium", 5.8, "mmol/L", "08:00")], "SUPPORTED", {}),
    ("Unit slip: mmol/L value written as mg/dL", "K 5.8 mg/dL (record 5.8 mmol/L)", c("potassium", 5.8, "mg/dL"),
     [r("a", "potassium", 5.8, "mmol/L", "08:00")], "CONTRADICTED", {}),
    ("Claim without unit", "K 5.8", c("potassium", 5.8, None),
     [r("a", "potassium", 5.8, "mmol/L", "08:00")], "NOT_VERIFIABLE", {}),
    ("Rising creatinine", "creatinine increasing", c("creatinine", kind="trend", direction="increasing"),
     [r("a", "creatinine", 1.1, "mg/dL", "2025-12-31T06:00:00Z"), r("b", "creatinine", 1.6, "mg/dL", "06:00")],
     "SUPPORTED", {}),
    ("Change within reporting precision", "creatinine increasing (1.0 -> 1.04)",
     c("creatinine", kind="trend", direction="increasing"),
     [r("a", "creatinine", "1.0", "mg/dL", "01:00"), r("b", "creatinine", "1.04", "mg/dL", "02:00")],
     "INSUFFICIENT_EVIDENCE", {}),
    ("Only one measurement", "creatinine increasing", c("creatinine", kind="trend", direction="increasing"),
     [r("a", "creatinine", 1.0, "mg/dL", "01:00")], "INSUFFICIENT_EVIDENCE", {}),
    ("'Stable' with a large swing", "K stable within 0.5 (4.0 -> 7.0 -> 4.0)",
     c("potassium", None, "mmol/L", kind="trend", direction="stable", threshold=0.5),
     [r("a", "potassium", 4.0, "mmol/L", "06:00"), r("b", "potassium", 7.0, "mmol/L", "08:00"),
      r("c", "potassium", 4.0, "mmol/L", "10:00")], "CONTRADICTED", {}),
    ("Rise visible only after the answer time", "creatinine increasing (rise at 14:00)",
     c("creatinine", kind="trend", direction="increasing"),
     [r("a", "creatinine", 1.0, "mg/dL", "08:00"), r("b", "creatinine", 2.0, "mg/dL", "14:00")],
     "CONTRADICTED", {}),
    ("Hedged free text", "'Potassium might be high'", "Potassium might be high",
     [r("a", "potassium", 5.8, "mmol/L", "08:00")], "NOT_VERIFIABLE", {}),
    ("Negated free text", "'Potassium is not 5.8 mmol/L'", "Potassium is not 5.8 mmol/L",
     [r("a", "potassium", 5.8, "mmol/L", "08:00")], "NOT_VERIFIABLE", {}),
    ("Simple free text", "'Potassium is 5.8 mmol/L'", "Potassium is 5.8 mmol/L",
     [r("a", "potassium", 5.8, "mmol/L", "08:00")], "SUPPORTED", {}),
]


def main() -> int:
    rows, bad = [], 0
    for i, (scenario, desc, claim, ev, expected, kw) in enumerate(CASES, 1):
        kw = dict(kw)
        aud_kw = kw.pop("_auditor", {})
        kw.setdefault("as_of", AS_OF)
        rep = Auditor(**aud_kw).verify([claim], ev, patient_id="P1", **kw)
        res = rep[0]
        if "AVAILABILITY_ASSUMED" in res.flags:
            scenario += " (flag: AVAILABILITY_ASSUMED)"
        ok = res.status.value == expected
        bad += not ok
        rows.append(f"| {i} | {scenario} | {desc} | `{expected}` | `{res.status.value}` | {'OK' if ok else '**MISMATCH**'} "
                    f"| `{res.rule}` |")
    md = ["# Validation cases", "",
          "Each row is a clinical scenario with the status a careful human reviewer would expect, and the status "
          "MedTrace actually returned. Answer time (`as_of`) is 2026-01-01 12:00 UTC unless noted. "
          "Regenerate with `python scripts/validation_cases.py --write`; the script exits 1 on any mismatch.", "",
          "| # | Scenario | Claim | Expected | Actual | | Deciding rule |", "|---|---|---|---|---|---|---|", *rows, "",
          f"{len(CASES) - bad}/{len(CASES)} cases match."]
    text = "\n".join(md) + "\n"
    if "--write" in sys.argv:
        Path(__file__).resolve().parents[1].joinpath("docs", "validation-cases.md").write_text(text, encoding="utf-8")
    print(text)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
