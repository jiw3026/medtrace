"""Regression tests for the third (owner) review: partial availability, unit rules, batch isolation."""
import pytest
from conftest import S, one, rec, trend, val

from medtrace import Auditor

AS_OF10 = "2026-01-01T10:00:00Z"


def partial():
    return [rec("k1", "potassium", "4.0", "mmol/L", "2026-01-01T08:00:00Z", avail="2026-01-01T08:30:00Z"),
            rec("k2", "potassium", "5.8", "mmol/L", "2026-01-01T09:00:00Z", avail=None)]


def test_P0_partial_availability_default_flags_assumption():
    r = one(val("potassium", "5.8", "mmol/L"), partial(), as_of=AS_OF10)
    assert r.status == S.SUPPORTED
    assert "AVAILABILITY_ASSUMED" in r.flags
    assert r.evidence_used[0]["available_at_source"] == "assumed_from_measured_at"
    assert any(c["rule"] == "temporal.availability_assumed" and c["outcome"] == "warn" for c in r.checks)


def test_P0_partial_availability_report_warning():
    rep = Auditor().verify([val("potassium", "5.8", "mmol/L")], partial(), patient_id="P1", as_of=AS_OF10)
    assert any("1 of 2" in w and "available_at" in w for w in rep.metadata["warnings"])


@pytest.mark.parametrize("value", ["5.8", "4.0"])
def test_P0_strict_policy_never_assumes(value):
    r = one(val("potassium", value, "mmol/L"), partial(), as_of=AS_OF10, availability_policy="strict")
    assert r.status == S.INSUFFICIENT_EVIDENCE
    assert "availability_unknown" in r.excluded


def test_P0_strict_policy_supports_when_provided():
    e = [rec("k1", "potassium", "4.0", "mmol/L", "2026-01-01T08:00:00Z", avail="2026-01-01T08:30:00Z")]
    assert one(val("potassium", "4.0", "mmol/L"), e, as_of=AS_OF10,
               availability_policy="strict").status == S.SUPPORTED


def test_P0_strict_trend():
    e = [rec("a", "creatinine", 1.0, "mg/dL", "2026-01-01T01:00:00Z", avail="2026-01-01T02:00:00Z"),
         rec("b", "creatinine", 2.0, "mg/dL", "2026-01-01T05:00:00Z", avail="2026-01-01T06:00:00Z"),
         rec("c", "creatinine", 0.5, "mg/dL", "2026-01-01T08:00:00Z")]
    assert one(trend("creatinine", "increasing"), e, as_of=AS_OF10,
               availability_policy="strict").status == S.INSUFFICIENT_EVIDENCE


def test_P0_invalid_policy():
    with pytest.raises(ValueError):
        Auditor(availability_policy="maybe")


def test_P0_cli_strict_flag(tmp_path):
    import json

    from medtrace.cli import main
    (tmp_path / "c.json").write_text(json.dumps([val("potassium", "5.8", "mmol/L")]), encoding="utf-8")
    (tmp_path / "e.json").write_text(json.dumps(partial()), encoding="utf-8")
    base = ["verify", str(tmp_path / "c.json"), str(tmp_path / "e.json"), "--patient-id", "P1", "--as-of", AS_OF10,
            "-q", "--fail-on", "INSUFFICIENT_EVIDENCE"]
    assert main(base) == 0
    assert main(base + ["--availability-policy", "strict"]) == 1


# Unit rules reviewed against independent references (docs/units-reference.md)
def test_potassium_mass_concentration_is_convertible():
    e = [rec("a", "potassium", "5.8", "mmol/L", "2026-01-01T08:00:00Z")]
    assert one(val("potassium", "22.7", "mg/dL"), e).status == S.SUPPORTED      # 5.8 mmol/L x 39.098 g/mol
    r = one(val("potassium", "5.8", "mg/dL"), e)                                  # unit slip: 5.8 mg/dL = 1.48 mmol/L
    assert r.status == S.CONTRADICTED


def test_unsupported_unit_message_is_not_impossible():
    r = one(val("potassium", "5.8", "%"), [rec("a", "potassium", "5.8", "mmol/L", "2026-01-01T08:00:00Z")])
    assert r.status == S.NOT_VERIFIABLE
    assert "not supported" in r.reason and "impossible" not in r.reason


# Batch isolation: verifying many patients in one call equals verifying each separately
def test_batch_isolation_matches_individual_runs():
    ev = []
    for p in range(6):
        for h in range(4):
            ev.append(rec(f"{p}-{h}", "sodium", 135 + p + h, "mmol/L", f"2026-01-01T0{h + 1}:00:00Z", pid=f"P{p}"))
    claims = [val("sodium", 135 + p + 3, "mmol/L", cid=f"c{p}", patient_id=f"P{p}") for p in range(6)] + \
             [val("sodium", 135 + ((p + 1) % 6) + 3, "mmol/L", cid=f"x{p}", patient_id=f"P{p}") for p in range(6)]
    together = Auditor().verify(claims, ev, as_of="2026-01-01T12:00:00Z")
    for r in together:
        alone = Auditor().verify([dict(c) for c in claims if c["claim_id"] == r.claim_id], ev,
                                 as_of="2026-01-01T12:00:00Z")[0]
        assert (r.status, [e["record_id"] for e in r.evidence_used]) == \
            (alone.status, [e["record_id"] for e in alone.evidence_used])
        assert all(e["patient_id"] == r.claim["patient_id"] for e in r.evidence_used)


# Found by the MIMIC-IV-format validation run: label spellings used in MIMIC did not resolve
@pytest.mark.parametrize("label,concept", [("Calcium, Total", "calcium"), ("Bilirubin, Total", "total bilirubin"),
                                           ("INR(PT)", "inr"), ("Urea Nitrogen", "bun"),
                                           ("White Blood Cells", "wbc"), ("Platelet Count", "platelets")])
def test_mimic_label_spellings_resolve(label, concept):
    from medtrace import default_registry
    assert default_registry().lookup(label).id == concept


@pytest.mark.parametrize("unit,symbol", [("units", "1"), ("#/uL", "/uL")])
def test_mimic_unit_spellings(unit, symbol):
    from medtrace.units import parse_unit
    assert parse_unit(unit).symbol == symbol


def test_mimic_ph_with_units():
    e = [rec("a", "pH", "7.38", "units", "2026-01-01T08:00:00Z")]
    assert one(val("ph", "7.38", None), e).status == S.SUPPORTED
