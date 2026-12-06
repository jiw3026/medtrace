"""Trend verification."""
from conftest import S, one, rec, trend


def series(vals, concept="creatinine", unit="mg/dL", start_hour=0):
    return [rec(f"s{i}", concept, v, unit, f"2026-01-01T{start_hour + i:02d}:00:00Z") for i, v in enumerate(vals)]


def test_increasing_supported():
    r = one(trend("creatinine", "increasing"), series([1.0, 1.2, 1.6]))
    assert r.status == S.SUPPORTED
    assert r.details["first"]["record_ids"] == ["s0"] and r.details["last"]["record_ids"] == ["s2"]
    assert r.details["n_timepoints"] == 3


def test_decreasing_contradicted():
    r = one(trend("creatinine", "decreasing"), series([1.0, 1.2, 1.6]))
    assert r.status == S.CONTRADICTED and r.details["direction_observed"] == "increasing"


def test_direction_aliases():
    assert one(trend("creatinine", "rising"), series([1.0, 1.6])).status == S.SUPPORTED
    assert one(trend("creatinine", "fell"), series([1.6, 1.0])).status == S.SUPPORTED
    assert one(trend("creatinine", "sideways"), series([1.6, 1.0])).status == S.NOT_VERIFIABLE
    assert one(trend("creatinine", None), series([1.6, 1.0])).status == S.NOT_VERIFIABLE


def test_insufficient_points():
    assert one(trend("creatinine", "increasing"), series([1.0])).status == S.INSUFFICIENT_EVIDENCE
    assert one(trend("creatinine", "increasing"), []).status == S.INSUFFICIENT_EVIDENCE


def test_same_timestamp_does_not_make_two_points():
    e = [rec("a", "creatinine", 1.0, "mg/dL", "2026-01-01T06:00:00Z"),
         rec("b", "creatinine", 1.0, "mg/dL", "2026-01-01T06:00:00Z")]
    r = one(trend("creatinine", "increasing"), e)
    assert r.status == S.INSUFFICIENT_EVIDENCE and r.rule == "trend.points"


def test_change_within_precision_is_ambiguous():
    r = one(trend("creatinine", "increasing"), series(["1.0", "1.04"]))
    assert r.status == S.INSUFFICIENT_EVIDENCE and r.rule == "trend.ambiguous"


def test_identical_values_contradict_increase():
    assert one(trend("creatinine", "increasing"), series([1.2, 1.2])).status == S.CONTRADICTED


def test_stable_requires_threshold():
    assert one(trend("creatinine", "stable"), series([1.2, 1.2])).status == S.NOT_VERIFIABLE
    assert one(trend("creatinine", "stable", threshold=0.3, unit="mg/dL"),
               series([1.2, 1.4])).status == S.SUPPORTED
    assert one(trend("creatinine", "stable", threshold=0.1, unit="mg/dL"),
               series([1.2, 1.4])).status == S.CONTRADICTED


def test_threshold_requires_unit():
    assert one(trend("creatinine", "increasing", threshold=0.3), series([1.0, 1.6])).status == S.NOT_VERIFIABLE


def test_threshold_increase():
    e = series([1.0, 1.2])
    assert one(trend("creatinine", "increasing", threshold=0.3, unit="mg/dL"), e).status == S.CONTRADICTED
    assert one(trend("creatinine", "increasing", threshold=0.1, unit="mg/dL"), e).status == S.SUPPORTED
    assert one(trend("creatinine", "increasing", threshold=-1, unit="mg/dL"), e).status == S.NOT_VERIFIABLE


def test_mixed_units_in_series():
    e = [rec("a", "creatinine", 1.0, "mg/dL", "2026-01-01T01:00:00Z"),
         rec("b", "creatinine", 150, "umol/L", "2026-01-01T02:00:00Z")]
    r = one(trend("creatinine", "increasing"), e)
    assert r.status == S.SUPPORTED and r.details["unit"] == "mg/dL"


def test_window_explicit():
    e = series([2.0, 1.0, 1.5, 3.0])
    w = dict(window_start="2026-01-01T01:00:00Z", window_end="2026-01-01T02:00:00Z")
    r = one(trend("creatinine", "increasing", **w), e)
    assert r.status == S.SUPPORTED
    assert r.details["first"]["time"] == "2026-01-01T01:00:00Z"
    assert r.details["last"]["time"] == "2026-01-01T02:00:00Z"


def test_non_monotonic_flag_and_method():
    e = series([1.0, 2.0, 1.2, 1.6])
    r = one(trend("creatinine", "increasing"), e)
    assert r.status == S.SUPPORTED and "NON_MONOTONIC" in r.flags
    r2 = one(trend("creatinine", "increasing", trend_method="monotonic"), e)
    assert r2.status == S.CONTRADICTED and r2.rule == "trend.monotonic"
    assert one(trend("creatinine", "increasing", trend_method="loess"), e).status == S.NOT_VERIFIABLE


def test_trend_future_leakage():
    # only one point before as_of (12:00); the rise happens at 14:00
    e = [rec("a", "creatinine", 1.0, "mg/dL", "2026-01-01T08:00:00Z"),
         rec("b", "creatinine", 2.0, "mg/dL", "2026-01-01T14:00:00Z")]
    r = one(trend("creatinine", "increasing"), e)
    assert r.status == S.CONTRADICTED and r.rule == "temporal.future_information"
    r2 = one(trend("creatinine", "increasing"), e, future_match_policy="insufficient")
    assert r2.status == S.INSUFFICIENT_EVIDENCE and "FUTURE_LEAKAGE_SUSPECTED" in r2.flags


def test_trend_future_leakage_flag_when_contradicted():
    e = [rec("a", "creatinine", 1.5, "mg/dL", "2026-01-01T08:00:00Z"),
         rec("b", "creatinine", 1.0, "mg/dL", "2026-01-01T10:00:00Z"),
         rec("c", "creatinine", 3.0, "mg/dL", "2026-01-01T14:00:00Z")]
    r = one(trend("creatinine", "increasing"), e)
    assert r.status == S.CONTRADICTED and "FUTURE_LEAKAGE_SUSPECTED" in r.flags


def test_trend_conflicting_endpoint():
    e = [rec("a", "creatinine", 1.0, "mg/dL", "2026-01-01T01:00:00Z"),
         rec("b1", "creatinine", 1.5, "mg/dL", "2026-01-01T02:00:00Z"),
         rec("b2", "creatinine", 0.7, "mg/dL", "2026-01-01T02:00:00Z")]
    assert one(trend("creatinine", "increasing"), e).status == S.CONFLICTING_EVIDENCE
    # endpoint disagreement that does not change the direction
    e2 = [rec("a", "creatinine", 1.0, "mg/dL", "2026-01-01T01:00:00Z"),
          rec("b1", "creatinine", 1.5, "mg/dL", "2026-01-01T02:00:00Z"),
          rec("b2", "creatinine", 1.7, "mg/dL", "2026-01-01T02:00:00Z")]
    r = one(trend("creatinine", "increasing"), e2)
    assert r.status == S.SUPPORTED and "CONFLICTING_RECORDS" in r.flags


def test_trend_observed_at_not_allowed():
    assert one(trend("creatinine", "increasing", observed_at="2026-01-01T01:00:00Z"),
               series([1.0, 2.0])).status == S.NOT_VERIFIABLE


def test_trend_other_patient_not_used():
    e = series([1.0, 2.0])
    for r in e:
        r["patient_id"] = "P2"
    assert one(trend("creatinine", "increasing"), e).status == S.INSUFFICIENT_EVIDENCE


def test_trend_custom_concept_without_unit():
    e = series([1.0, 2.0], concept="my score", unit="mg/L")
    assert one(trend("my score", "increasing"), e).status == S.SUPPORTED
