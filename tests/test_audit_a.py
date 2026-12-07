"""Regression tests for independent audit A (verification logic). Each reproduces a confirmed finding."""
import pytest
from conftest import AS_OF, S, one, rec, trend, val

from medtrace import Auditor, ConceptRegistry, InputError, load_evidence, parse_claim_text
from medtrace.units import UnitError, convert, parse_unit

T = "2026-01-01T08:00:00Z"


# A1 (critical): a newer but unusable record must not let an older record decide "latest"
@pytest.mark.parametrize("bad", [dict(unit="mEq"), dict(value="6.5 H"), dict(unit=None), dict(unit="%")])
def test_A1_unusable_newer_record_blocks_support(bad):
    newer = rec("new", "potassium", "6.5", "mmol/L", "2026-01-01T10:00:00Z")
    newer.update(bad)
    e = [rec("old", "potassium", "4.0", "mmol/L", "2026-01-01T06:00:00Z"), newer]
    r = one(val("potassium", "4.0", "mmol/L"), e)
    assert r.status == S.INSUFFICIENT_EVIDENCE
    assert "UNUSABLE_NEWER_RECORD" in r.flags


def test_A1_invalid_timestamp_record_blocks_latest():
    e = [rec("old", "potassium", "4.0", "mmol/L", "2026-01-01T06:00:00Z"),
         rec("bad", "potassium", "6.5", "mmol/L", "2026-01-01T25:00:00Z")]
    assert one(val("potassium", "4.0", "mmol/L"), e).status == S.INSUFFICIENT_EVIDENCE


def test_A1_unusable_older_or_future_record_does_not_block():
    e = [rec("bad_old", "potassium", "x", "mmol/L", "2026-01-01T02:00:00Z"),
         rec("ok", "potassium", "4.0", "mmol/L", "2026-01-01T06:00:00Z"),
         rec("bad_future", "potassium", "x", "mmol/L", "2026-01-01T14:00:00Z"),
         rec("cancelled", "potassium", None, "mmol/L", "2026-01-01T09:00:00Z")]  # missing value carries no info
    assert one(val("potassium", "4.0", "mmol/L"), e).status == S.SUPPORTED


def test_A1b_same_time_unusable_record():
    e = [rec("a", "potassium", "4.0", "mmol/L", T), rec("b", "potassium", "6.5", "meq", T)]
    r = one(val("potassium", "4.0", "mmol/L"), e)
    assert r.status == S.INSUFFICIENT_EVIDENCE
    r2 = one(val("potassium", "4.0", "mmol/L", observed_at=T), e)
    assert r2.status == S.INSUFFICIENT_EVIDENCE


def test_A1_selector_all_and_any():
    w = dict(window_start="2026-01-01T00:00:00Z")
    e = [rec("a", "potassium", "4.0", "mmol/L", "2026-01-01T06:00:00Z"),
         rec("b", "potassium", "6.5", "meq", "2026-01-01T07:00:00Z")]
    assert one(val("potassium", "4.0", "mmol/L", selector="all", **w), e).status == S.INSUFFICIENT_EVIDENCE
    assert one(val("potassium", "4.0", "mmol/L", selector="any", **w), e).status == S.SUPPORTED


def test_A1_trend_unusable_record_after_last_point():
    e = [rec("a", "creatinine", 1.0, "mg/dL", "2026-01-01T01:00:00Z"),
         rec("b", "creatinine", 2.0, "mg/dL", "2026-01-01T02:00:00Z"),
         rec("c", "creatinine", "0.5 L", "mg/dL", "2026-01-01T03:00:00Z")]
    assert one(trend("creatinine", "increasing"), e).status == S.INSUFFICIENT_EVIDENCE


# A2 (critical): "stable" must hold over the whole window
@pytest.mark.parametrize("method", ["endpoints", "monotonic"])
def test_A2_stable_with_excursion(method):
    e = [rec("a", "potassium", "4.0", "mmol/L", "2026-01-01T06:00:00Z"),
         rec("b", "potassium", "7.0", "mmol/L", "2026-01-01T08:00:00Z"),
         rec("c", "potassium", "4.0", "mmol/L", "2026-01-01T10:00:00Z")]
    r = one(trend("potassium", "stable", threshold="0.5", unit="mmol/L", trend_method=method), e)
    assert r.status == S.CONTRADICTED and r.rule == "trend.range"


# A3 (major): absence of evidence at the claimed time/window must not become CONTRADICTED
def test_A3_future_record_at_other_time_does_not_contradict():
    e = [rec("r", "potassium", "5.8", "mmol/L", "2026-01-01T07:00:00Z", avail="2026-01-01T13:00:00Z")]
    r = one(val("potassium", "5.8", "mmol/L", observed_at=T), e)
    assert r.status == S.INSUFFICIENT_EVIDENCE


def test_A3b_future_record_outside_window_does_not_contradict():
    e = [rec("r", "potassium", "5.8", "mmol/L", "2026-01-01T09:00:00Z", avail="2026-01-01T13:00:00Z")]
    r = one(val("potassium", "5.8", "mmol/L", selector="any", window_start="2026-01-01T00:00:00Z",
                window_end="2026-01-01T02:00:00Z"), e)
    assert r.status == S.INSUFFICIENT_EVIDENCE


def test_A3_future_record_inside_window_still_detected():
    e = [rec("r", "potassium", "5.8", "mmol/L", "2026-01-01T01:00:00Z", avail="2026-01-01T13:00:00Z")]
    r = one(val("potassium", "5.8", "mmol/L", selector="any", window_start="2026-01-01T00:00:00Z",
                window_end="2026-01-01T02:00:00Z"), e)
    assert r.status == S.CONTRADICTED and r.rule == "temporal.future_information"


# A4 (major): ambiguous future trend must not count as the claimed direction
def test_A4_ambiguous_future_trend():
    e = [rec("a", "potassium", "5.8", "mmol/L", "2026-01-01T06:00:00Z"),
         rec("b", "potassium", "5.9", "mmol/L", T, avail="2026-01-01T13:00:00Z")]
    r = one(trend("potassium", "increasing"), e)
    assert r.status == S.INSUFFICIENT_EVIDENCE and "FUTURE_LEAKAGE_SUSPECTED" not in r.flags


# A5 (major): different codes must never be compared just because names agree
def test_A5_code_mismatch_not_compared():
    e = [rec("u", "Glucose", "100", "mg/dL", T, code="51478")]
    r = one({"concept": "glucose", "code": "50931", "value": "100", "unit": "mg/dL"}, e)
    assert r.status == S.INSUFFICIENT_EVIDENCE and "code_mismatch" in r.excluded
    e2 = [rec("x", "Protein", "3", "g/dL", T, code="FLUID-1")]
    assert one({"concept": "Protein", "code": "SERUM-9", "value": "3", "unit": "g/dL"}, e2).status == \
        S.INSUFFICIENT_EVIDENCE
    # matching code is fine; record without code is matched by name
    assert one({"concept": "glucose", "code": "50931", "value": "100", "unit": "mg/dL"},
               [rec("b", "Glucose", "100", "mg/dL", T, code="50931")]).status == S.SUPPORTED
    assert one({"concept": "glucose", "code": "50931", "value": "100", "unit": "mg/dL"},
               [rec("c", "Glucose", "100", "mg/dL", T)]).status == S.SUPPORTED


def test_A5b_name_code_disagreement_excluded():
    reg = ConceptRegistry()
    reg.add_alias("sodium", codes=["50983"])
    e = [rec("r", "Potassium", "140", "mmol/L", T, code="50983")]
    rep = Auditor(registry=reg).verify([val("sodium", "140", "mmol/L")], e, patient_id="P1", as_of=AS_OF)
    assert rep[0].status == S.INSUFFICIENT_EVIDENCE
    assert rep.data_issues["counts"]["concept_code_conflict"] == 1
    rep2 = Auditor(registry=reg).verify([{"concept": "potassium", "code": "50983", "value": 1, "unit": "mmol/L"}],
                                        e, patient_id="P1")
    assert rep2[0].status == S.NOT_VERIFIABLE


# A6 (major): loaders must not turn bad schema into good data
def test_A6_near_miss_column_rejected(tmp_path):
    p = tmp_path / "ev.csv"
    p.write_text("record_id,patient_id,concept,value,unit,measured_at,Available_At\n"
                 "r1,P1,potassium,5.8,mmol/L,2026-01-01T08:00:00Z,2026-01-01T15:00:00Z\n", encoding="utf-8")
    with pytest.raises(InputError, match="available_at"):
        load_evidence(p)


def test_A6_near_miss_key_in_python_records_excluded():
    e = [{"record_id": "r1", "patient_id": "P1", "concept": "potassium", "value": 5.8, "unit": "mmol/L",
          "measured_at": T, "Available At": "2026-01-01T15:00:00Z"}]
    rep = Auditor().verify([val("potassium", 5.8, "mmol/L")], e, patient_id="P1", as_of=AS_OF)
    assert rep[0].status == S.INSUFFICIENT_EVIDENCE
    assert rep.data_issues["counts"]["ambiguous_field_name"] == 1


def test_A6b_whitespace_duplicate_header(tmp_path):
    p = tmp_path / "ev.csv"
    p.write_text("record_id,patient_id,concept,value, value,unit,measured_at\n"
                 "r1,P1,potassium,5.8,3.1,mmol/L,2026-01-01T08:00:00Z\n", encoding="utf-8")
    with pytest.raises(InputError, match="duplicate"):
        load_evidence(p)


def test_A6c_json_duplicate_keys(tmp_path):
    p = tmp_path / "ev.json"
    p.write_text('[{"concept":"potassium","value":5.8,"value":3.1}]', encoding="utf-8")
    with pytest.raises(InputError, match="duplicate key"):
        load_evidence(p)


def test_A6d_missing_available_at_warned():
    e = [rec("r", "potassium", 5.8, "mmol/L", T)]
    rep = Auditor().verify([val("potassium", 5.8, "mmol/L")], e, patient_id="P1", as_of=AS_OF)
    assert any("available_at" in w for w in rep.metadata["warnings"])


# A7: NA is a missing-value marker, not sodium
def test_A7_NA_is_missing():
    rep = Auditor().verify([val("sodium", 140, "mmol/L")], [rec("r", "NA", 140, "mmol/L", T)],
                           patient_id="P1", as_of=AS_OF)
    assert rep[0].status == S.INSUFFICIENT_EVIDENCE
    assert rep.data_issues["counts"]["missing_concept"] == 1
    assert one(val("Na+", 140, "mmol/L"), [rec("r", "sodium", 140, "mmol/L", T)]).status == S.SUPPORTED


# A8: allow_undated must still respect a known available_at
def test_A8_allow_undated_respects_available_at():
    e = [rec("r", "potassium", "5.8", "mmol/L", None, avail="2026-01-05T00:00:00Z")]
    r = one(val("potassium", "5.8", "mmol/L", selector="any"), e, allow_undated=True)
    assert r.status != S.SUPPORTED


# A9: integer-valued numeric id strings are normalised (as documented)
def test_A9_string_float_ids():
    assert one(val("potassium", "5.8", "mmol/L"), [rec("r", "potassium", "5.8", "mmol/L", T, pid="12345.0")],
               patient_id="12345").status == S.SUPPORTED
    assert one(val("potassium", "5.8", "mmol/L", patient_id="12345.0"),
               [rec("r", "potassium", "5.8", "mmol/L", T, pid="12345")], patient_id=12345).status == S.SUPPORTED


# A10: scientific notation must not widen tolerance beyond unit precision
def test_A10_scientific_notation():
    assert one(val("sodium", "1e2", "mmol/L"), [rec("r", "sodium", "140", "mmol/L", T)]).status == S.CONTRADICTED
    assert one(val("sodium", "1.4e2", "mmol/L"), [rec("r", "sodium", "140", "mmol/L", T)]).status == S.SUPPORTED


# A11: parser
@pytest.mark.parametrize("text", ["Potassium => 5.8 mmol/L", "Potassium =< 5.8 mmol/L",
                                  "Creatinine hasn't increased", "Creatinine isn't increasing"])
def test_A11_parser_rejections(text):
    assert parse_claim_text(text)[0] is None


# A12: unit aliases
def test_A12_unit_aliases():
    for bad in ("gr/dl", "C", "F"):
        with pytest.raises(UnitError):
            parse_unit(bad)
    assert convert(5, parse_unit("mIU/mL"), parse_unit("IU/L")) == 5
