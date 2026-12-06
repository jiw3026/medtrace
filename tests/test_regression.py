"""Regression tests for bugs found during development (each reproduces a real bug)."""
import pytest
from conftest import S, rec, run, val

from medtrace import Auditor
from medtrace.units import UnitError, parse_unit

T = "2026-01-01T08:00:00Z"


def test_bug1_uppercase_M_was_parsed_as_metre():
    # "M" (molar) normalised to "m" and silently became metre.
    for s in ("M", "mM", "uM", "\u00b5M", "nM"):
        with pytest.raises(UnitError):
            parse_unit(s)


def test_bug2_blank_csv_fields_treated_as_present():
    # observed_at="" made every CSV trend claim NOT_VERIFIABLE.
    e = [rec("a", "creatinine", 1.0, "mg/dL", "2026-01-01T01:00:00Z"),
         rec("b", "creatinine", 1.6, "mg/dL", "2026-01-01T02:00:00Z")]
    c = {"claim_id": "c", "type": "trend", "concept": "creatinine", "value": "", "unit": "", "observed_at": "",
         "window_start": "", "direction": "increasing", "threshold": "", "selector": " ", "comparator": "",
         "trend_method": ""}
    assert run([c], e)[0].status == S.SUPPORTED


def test_bug3_allow_undated_ignored_when_as_of_set():
    e = [rec("a", "lactate", 2.4, "mmol/L", None)]
    r = run([val("lactate", 2.4, "mmol/L", selector="any")], e, allow_undated=True)[0]
    assert r.status == S.SUPPORTED


def test_bug4_conflict_reported_even_when_irrelevant_to_claim():
    # two same-time records 140/141 both satisfy "> 139"; used to return CONFLICTING_EVIDENCE.
    e = [rec("a", "sodium", 140, "mmol/L", T), rec("b", "sodium", 141, "mmol/L", T)]
    r = run([val("sodium", 139, "mmol/L", comparator=">")], e)[0]
    assert r.status == S.SUPPORTED and "CONFLICTING_RECORDS" in r.flags


def test_bug5_extreme_timestamps_crashed_with_overflow():
    from medtrace.timeutil import TimeParseError, parse_timestamp
    for s in ("0001-01-01T00:00:00+01:00", "9999-12-31T23:59:59-01:00"):
        with pytest.raises(TimeParseError):
            parse_timestamp(s)
    e = [rec("a", "potassium", 1, "mmol/L", "0001-01-01T00:00:00+01:00")]
    rep = Auditor(observed_at_tolerance_minutes=60).verify(
        [val("potassium", 1, "mmol/L", observed_at="0001-01-01T00:00:00Z"),
         val("potassium", 1, "mmol/L", cid="c2", observed_at="9999-12-31T23:59:00Z")], e, patient_id="P1")
    assert all(r.status in (S.INSUFFICIENT_EVIDENCE, S.NOT_VERIFIABLE) for r in rep)


def test_bug6_zero_with_huge_exponent_crashed_or_matched_everything():
    from medtrace.schema import parse_number
    assert parse_number("0e400") == (0.0, 0.5)
    assert parse_number("0e3") == (0.0, 0.5)
    e = [rec("a", "potassium", 400, "mmol/L", T)]
    assert run([val("potassium", "0e3", "mmol/L")], e)[0].status == S.CONTRADICTED


@pytest.mark.skipif(__import__("sys").platform.startswith("win"), reason="needs a POSIX shell and head")
def test_bug7_broken_pipe_traceback():
    import subprocess
    import sys
    p = subprocess.run(f'"{sys.executable}" -m medtrace concepts | head -1', shell=True, capture_output=True,
                       text=True)
    assert "Traceback" not in p.stderr
