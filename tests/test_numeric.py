"""Numerical, unit and precision verification."""

import pytest
from conftest import S, one, rec, val

from medtrace.schema import NumberParseError, parse_number

T = "2026-01-01T08:00:00Z"


def ev(value, unit="mmol/L", concept="potassium", **kw):
    return [rec("r1", concept, value, unit, T, **kw)]


def test_exact_match_supported():
    r = one(val("potassium", 5.8, "mmol/L"), ev(5.8))
    assert r.status == S.SUPPORTED
    assert r.evidence_used[0]["record_id"] == "r1"
    assert "numeric.compare" in r.rules_applied


def test_wrong_value_contradicted():
    assert one(val("potassium", 4.2, "mmol/L"), ev(5.8)).status == S.CONTRADICTED


@pytest.mark.parametrize("claim,record,status", [
    (5.8, "5.80", S.SUPPORTED),          # trailing zero
    ("5.80", 5.8, S.SUPPORTED),
    (5.8, 5.83, S.SUPPORTED),            # claim rounded to 1 decimal
    (5.8, 5.86, S.CONTRADICTED),         # rounds to 5.9
    (5.8, 5.849, S.SUPPORTED),
    (5.8, 5.851, S.CONTRADICTED),
    (6, 5.6, S.SUPPORTED),               # integer claim: rounding of 5.6
    (6, 5.4, S.CONTRADICTED),
    ("5.83", 5.8, S.CONTRADICTED),       # over-precise claim
    (0.1 + 0.2, 0.3, S.SUPPORTED),       # float noise
])
def test_rounding_semantics(claim, record, status):
    assert one(val("potassium", claim, "mmol/L"), ev(record)).status == status


def test_over_precise_flagged():
    r = one(val("potassium", "5.83", "mmol/L"), ev(5.8))
    assert "CLAIM_MORE_PRECISE_THAN_RECORD" in r.flags


def test_exact_precision_mode():
    assert one(val("potassium", 5.8, "mmol/L"), ev(5.83), precision="exact").status == S.CONTRADICTED
    assert one(val("potassium", 5.8, "mmol/L"), ev("5.800"), precision="exact").status == S.SUPPORTED


def test_explicit_tolerance():
    assert one(val("potassium", 5.8, "mmol/L", tolerance_abs=0.2), ev(5.95)).status == S.SUPPORTED
    assert one(val("potassium", 5.8, "mmol/L", tolerance_abs=0.1), ev(5.95)).status == S.CONTRADICTED
    assert one(val("potassium", 100, "mmol/L", tolerance_rel=0.05), ev(104)).status == S.SUPPORTED
    r = one(val("potassium", 5.8, "mmol/L", tolerance_abs=-1), ev(5.8))
    assert r.status == S.NOT_VERIFIABLE


@pytest.mark.parametrize("cmp,claim,record,status", [
    (">", 5.0, 5.8, S.SUPPORTED), (">", 5.8, 5.8, S.CONTRADICTED), (">=", 5.8, 5.8, S.SUPPORTED),
    ("<", 6.0, 5.8, S.SUPPORTED), ("<=", 5.8, 5.8, S.SUPPORTED), ("<", 5.0, 5.8, S.CONTRADICTED),
    ("above", 5.5, 5.8, S.SUPPORTED), ("below", 5.5, 5.8, S.CONTRADICTED),
])
def test_comparators(cmp, claim, record, status):
    assert one(val("potassium", claim, "mmol/L", comparator=cmp), ev(record)).status == status


def test_unknown_comparator():
    assert one(val("potassium", 5, "mmol/L", comparator="~"), ev(5)).status == S.NOT_VERIFIABLE


# ---- unit conversion ------------------------------------------------------
@pytest.mark.parametrize("concept,cv,cu,rv,ru,status", [
    ("glucose", 5.5, "mmol/L", 99, "mg/dL", S.SUPPORTED),
    ("glucose", 99, "mg/dL", 5.5, "mmol/L", S.SUPPORTED),
    ("glucose", 6.0, "mmol/L", 99, "mg/dL", S.CONTRADICTED),
    ("creatinine", 88, "umol/L", 1.0, "mg/dL", S.SUPPORTED),
    ("creatinine", 120, "umol/L", 1.0, "mg/dL", S.CONTRADICTED),
    ("potassium", 5.8, "mEq/L", 5.8, "mmol/L", S.SUPPORTED),
    ("calcium", 5.0, "mEq/L", 2.5, "mmol/L", S.SUPPORTED),
    ("wbc", 12100, "/uL", 12.1, "10^9/L", S.SUPPORTED),
    ("temperature", 98.6, "degF", 37.0, "degC", S.SUPPORTED),
    ("hemoglobin", 98, "g/L", 9.8, "g/dL", S.SUPPORTED),
])
def test_unit_conversion(concept, cv, cu, rv, ru, status):
    assert one(val(concept, cv, cu), ev(rv, ru, concept)).status == status


def test_converted_value_recorded_in_provenance():
    r = one(val("glucose", 5.5, "mmol/L"), ev(99, "mg/dL", "glucose"))
    used = r.evidence_used[0]
    assert used["unit"] == "mg/dL" and used["compared_unit"] == "mmol/L"
    assert used["compared_value"] == pytest.approx(5.495, rel=1e-3)


def test_claim_unit_incompatible_with_concept():
    r = one(val("potassium", 5.8, "mg/dL"), ev(5.8))
    assert r.status == S.NOT_VERIFIABLE and r.rule == "unit.incompatible"


def test_claim_unknown_unit():
    r = one(val("potassium", 5.8, "mmol/kg/xyz"), ev(5.8))
    assert r.status == S.NOT_VERIFIABLE and r.rule == "unit.unknown"


def test_claim_missing_unit():
    r = one(val("potassium", 5.8, None), ev(5.8))
    assert r.status == S.NOT_VERIFIABLE and "UNIT_MISSING" in r.flags


def test_unitless_concept_without_unit():
    assert one(val("inr", 1.3, None), ev(1.3, None, "inr")).status == S.SUPPORTED
    assert one(val("ph", 7.35, ""), ev("7.35", "", "ph")).status == S.SUPPORTED


def test_record_missing_unit_excluded():
    r = one(val("potassium", 5.8, "mmol/L"), ev(5.8, None))
    assert r.status == S.INSUFFICIENT_EVIDENCE
    assert "unit_missing" in r.excluded


def test_record_incompatible_unit_excluded():
    r = one(val("potassium", 5.8, "mmol/L"), ev(5.8, "%"))
    assert r.status == S.INSUFFICIENT_EVIDENCE
    assert "unit_incompatible" in r.excluded


def test_custom_concept_same_unit_only():
    e = ev(3.0, "mg/L", "my special marker")
    assert one(val("My_Special-Marker", 3.0, "mg/L"), e).status == S.SUPPORTED
    assert one(val("my special marker", 0.3, "mg/dL"), e).status == S.SUPPORTED  # same dimension
    r = one(val("my special marker", 3.0, "mmol/L"), e)
    assert r.status == S.INSUFFICIENT_EVIDENCE and "unit_incompatible" in r.excluded
    assert "UNREGISTERED_CONCEPT" in r.flags


# ---- different concepts are never compared ---------------------------------
def test_different_concepts_not_compared():
    e = [rec("r1", "sodium", 140, "mmol/L", T)]
    r = one(val("potassium", 140, "mmol/L"), e)
    assert r.status == S.INSUFFICIENT_EVIDENCE


def test_similar_names_not_fuzzy_matched():
    e = [rec("r1", "troponin t", 15, "ng/L", T)]
    assert one(val("troponin i", 15, "ng/L"), e).status == S.INSUFFICIENT_EVIDENCE
    e2 = [rec("r1", "ionized calcium", 1.2, "mmol/L", T)]
    assert one(val("calcium", 1.2, "mmol/L"), e2).status == S.INSUFFICIENT_EVIDENCE


def test_alias_matching():
    e = [rec("r1", "K", 5.8, "mmol/L", T)]
    assert one(val("serum potassium", 5.8, "mmol/L"), e).status == S.SUPPORTED


# ---- invalid values -------------------------------------------------------
@pytest.mark.parametrize("bad", ["abc", "5,8", "<0.01", "5.8 mmol/L", True, [5.8], "1,200"])
def test_record_non_numeric_excluded(bad):
    r = one(val("potassium", 5.8, "mmol/L"), ev(bad))
    assert r.status == S.INSUFFICIENT_EVIDENCE


@pytest.mark.parametrize("bad", [float("nan"), None, "", "NaN"])
def test_record_missing_value(bad):
    r = one(val("potassium", 5.8, "mmol/L"), ev(bad))
    assert r.status == S.INSUFFICIENT_EVIDENCE and "missing_value" in r.excluded


@pytest.mark.parametrize("bad", [float("inf"), float("-inf"), "inf", "-Infinity", "1e999"])
def test_record_non_finite(bad):
    r = one(val("potassium", 5.8, "mmol/L"), ev(bad))
    assert r.status == S.INSUFFICIENT_EVIDENCE and "non_finite_value" in r.excluded


@pytest.mark.parametrize("bad", [None, "", float("nan"), float("inf"), "abc", True, "1e999"])
def test_claim_invalid_value(bad):
    r = one(val("potassium", bad, "mmol/L"), ev(5.8))
    assert r.status == S.NOT_VERIFIABLE


def test_parse_number_precision():
    assert parse_number("5.2") == (5.2, pytest.approx(0.05))
    assert parse_number("140")[1] == 0.5
    assert parse_number(140)[1] == 0.5
    assert parse_number("1.2e3") == (1200.0, 0.5)  # precision capped at units (audit A10)
    assert parse_number("  -0.50 ")[1] == pytest.approx(0.005)
    assert parse_number(None) is None
    with pytest.raises(NumberParseError):
        parse_number(object())


def test_numpy_like_scalars():
    np = pytest.importorskip("numpy")
    assert one(val("potassium", np.float64(5.8), "mmol/L"), ev(np.float32(5.8))).status == S.SUPPORTED
    assert one(val("potassium", np.int64(6), "mmol/L"), ev(np.int64(6))).status == S.SUPPORTED
