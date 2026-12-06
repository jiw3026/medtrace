"""Temporal verification: as_of cutoff, availability, windows, timezones."""
import pytest
from conftest import AS_OF, S, one, rec, run, val

from medtrace import Auditor


def test_future_record_excluded_latest_uses_available(k_series):
    r = one(val("potassium", 5.8, "mmol/L"), k_series)
    assert r.status == S.SUPPORTED
    assert r.excluded["measured_after_as_of"]["record_ids"] == ["k3"]


def test_claim_matching_only_future_value(k_series):
    r = one(val("potassium", 6.3, "mmol/L"), k_series)
    assert r.status == S.CONTRADICTED
    assert "FUTURE_LEAKAGE_SUSPECTED" in r.flags
    assert r.details["matching_future_record_ids"] == ["k3"]


def test_future_only_evidence_policy():
    e = [rec("f", "lactate", 2.4, "mmol/L", "2026-01-01T13:00:00Z")]
    r = one(val("lactate", 2.4, "mmol/L"), e)
    assert r.status == S.CONTRADICTED and r.rule == "temporal.future_information"
    r2 = one(val("lactate", 2.4, "mmol/L"), e, future_match_policy="insufficient")
    assert r2.status == S.INSUFFICIENT_EVIDENCE and "FUTURE_LEAKAGE_SUSPECTED" in r2.flags


def test_future_only_non_matching_is_insufficient_not_false():
    e = [rec("f", "lactate", 9.9, "mmol/L", "2026-01-01T13:00:00Z")]
    r = one(val("lactate", 2.4, "mmol/L"), e)
    assert r.status == S.INSUFFICIENT_EVIDENCE


def test_measured_before_but_available_after_as_of():
    e = [rec("a", "lactate", 2.4, "mmol/L", "2026-01-01T11:30:00Z", avail="2026-01-01T12:20:00Z")]
    r = one(val("lactate", 2.4, "mmol/L"), e)
    assert r.status == S.CONTRADICTED and r.rule == "temporal.future_information"
    assert "not_yet_available_at_as_of" in r.excluded


def test_record_exactly_at_as_of_is_included():
    e = [rec("a", "lactate", 2.4, "mmol/L", AS_OF, avail=AS_OF)]
    assert one(val("lactate", 2.4, "mmol/L"), e).status == S.SUPPORTED


def test_available_one_second_after_as_of_excluded():
    e = [rec("a", "lactate", 2.4, "mmol/L", AS_OF, avail="2026-01-01T12:00:01Z")]
    assert one(val("lactate", 2.4, "mmol/L"), e).status == S.CONTRADICTED


def test_timezones_normalised():
    # 20:00+09:00 == 11:00Z  (before as_of)   ; 22:00+09:00 == 13:00Z (after)
    e = [rec("a", "lactate", 2.0, "mmol/L", "2026-01-01T20:00:00+09:00"),
         rec("b", "lactate", 3.0, "mmol/L", "2026-01-01T22:00:00+09:00")]
    assert one(val("lactate", 2.0, "mmol/L"), e).status == S.SUPPORTED
    # as_of given in another zone
    r = run([val("lactate", 3.0, "mmol/L")], e, as_of="2026-01-01T23:00:00+09:00")[0]
    assert r.status == S.SUPPORTED


def test_shuffled_input_order_does_not_matter(k_series):
    import random
    ev = list(k_series) + [rec("k0", "potassium", 3.9, "mmol/L", "2025-12-31T02:00:00Z")]
    statuses = set()
    for seed in range(10):
        random.Random(seed).shuffle(ev)
        statuses.add(one(val("potassium", 5.8, "mmol/L"), list(ev)).status)
    assert statuses == {S.SUPPORTED}


def test_naive_timestamps_rejected_by_default():
    e = [rec("a", "lactate", 2.4, "mmol/L", "2026-01-01T08:00:00")]
    r = one(val("lactate", 2.4, "mmol/L"), e)
    assert r.status == S.INSUFFICIENT_EVIDENCE and "invalid_timestamp" in r.excluded
    r2 = one(val("lactate", 2.4, "mmol/L"), e, assume_timezone="UTC")
    assert r2.status == S.SUPPORTED


def test_naive_as_of_rejected():
    with pytest.raises(ValueError):
        Auditor().verify([], [], patient_id="P1", as_of="2026-01-01T12:00:00")
    with pytest.raises(ValueError):
        Auditor().verify([], [], patient_id="P1", as_of="not a date")


def test_invalid_record_timestamp():
    e = [rec("a", "lactate", 2.4, "mmol/L", "2026-02-30T08:00:00Z")]
    r = one(val("lactate", 2.4, "mmol/L"), e)
    assert r.status == S.INSUFFICIENT_EVIDENCE and "invalid_timestamp" in r.excluded


def test_undated_record_not_used_for_latest():
    e = [rec("a", "lactate", 2.4, "mmol/L", None)]
    r = one(val("lactate", 2.4, "mmol/L"), e)
    assert r.status == S.INSUFFICIENT_EVIDENCE and "undated" in r.excluded


def test_undated_allowed_without_as_of_for_any():
    e = [rec("a", "lactate", 2.4, "mmol/L", None)]
    r = one(val("lactate", 2.4, "mmol/L", selector="any"), e, as_of=None)
    assert r.status == S.SUPPORTED
    r2 = one(val("lactate", 2.4, "mmol/L", selector="any"), e)  # as_of set -> unknown availability
    assert r2.status == S.INSUFFICIENT_EVIDENCE
    r3 = one(val("lactate", 2.4, "mmol/L", selector="any"), e, allow_undated=True)
    assert r3.status == S.SUPPORTED


def test_no_as_of_warns_and_uses_all(k_series):
    rep = run([val("potassium", 6.3, "mmol/L")], k_series, as_of=None)
    assert rep[0].status == S.SUPPORTED
    assert any("as_of" in w for w in rep.metadata["warnings"])


def test_available_before_measured_is_clamped():
    e = [rec("a", "lactate", 2.4, "mmol/L", "2026-01-01T11:00:00Z", avail="2026-01-01T09:00:00Z")]
    rep = run([val("lactate", 2.4, "mmol/L")], e)
    assert rep[0].status == S.SUPPORTED
    assert rep.data_issues["counts"]["available_before_measured"] == 1


def test_invalid_available_at_excluded_when_as_of_set():
    e = [rec("a", "lactate", 2.4, "mmol/L", "2026-01-01T11:00:00Z", avail="garbage")]
    r = one(val("lactate", 2.4, "mmol/L"), e)
    assert r.status == S.INSUFFICIENT_EVIDENCE


# ---- claims with explicit time ---------------------------------------------
def test_observed_at_exact(k_series):
    assert one(val("potassium", 4.1, "mmol/L", observed_at="2026-01-01T02:00:00Z"), k_series).status == S.SUPPORTED
    assert one(val("potassium", 5.8, "mmol/L", observed_at="2026-01-01T02:00:00Z"), k_series).status == \
        S.CONTRADICTED


def test_right_value_wrong_time(k_series):
    r = one(val("potassium", 5.8, "mmol/L", observed_at="2026-01-01T05:00:00Z"), k_series)
    assert r.status == S.INSUFFICIENT_EVIDENCE
    assert "VALUE_MATCHES_OTHER_TIME" in r.flags


def test_observed_at_tolerance(k_series):
    c = val("potassium", 5.8, "mmol/L", observed_at="2026-01-01T08:10:00Z")
    assert one(c, k_series).status == S.INSUFFICIENT_EVIDENCE
    assert one(c, k_series, observed_at_tolerance_minutes=15).status == S.SUPPORTED


def test_claim_time_after_as_of(k_series):
    r = one(val("potassium", 6.3, "mmol/L", observed_at="2026-01-01T14:00:00Z"), k_series)
    assert r.status == S.CONTRADICTED and r.rule == "temporal.claim_after_as_of"


def test_claim_window_in_future(k_series):
    r = one(val("potassium", 6.3, "mmol/L", window_start="2026-01-01T13:00:00Z", selector="any"), k_series)
    assert r.status == S.CONTRADICTED and r.rule == "temporal.claim_after_as_of"


def test_window_end_clipped(k_series):
    r = one(val("potassium", 6.3, "mmol/L", window_start="2026-01-01T00:00:00Z",
                window_end="2026-01-02T00:00:00Z", selector="any"), k_series)
    assert "WINDOW_CLIPPED_TO_AS_OF" in r.flags
    assert r.status == S.CONTRADICTED  # 6.3 only available after as_of


def test_window_selectors(k_series):
    w = dict(window_start="2026-01-01T00:00:00Z", window_end="2026-01-01T09:00:00Z")
    assert one(val("potassium", 4.1, "mmol/L", selector="any", **w), k_series).status == S.SUPPORTED
    assert one(val("potassium", 4.1, "mmol/L", selector="all", **w), k_series).status == S.CONTRADICTED
    assert one(val("potassium", 4.0, "mmol/L", selector="all", comparator=">", **w), k_series).status == \
        S.SUPPORTED
    assert one(val("potassium", 4.1, "mmol/L", selector="latest", **w), k_series).status == S.CONTRADICTED


def test_invalid_claim_times(k_series):
    assert one(val("potassium", 5.8, "mmol/L", observed_at="nope"), k_series).status == S.NOT_VERIFIABLE
    bad = one(val("potassium", 5.8, "mmol/L", window_start="2026-01-01T09:00:00Z",
                  window_end="2026-01-01T08:00:00Z"), k_series)
    assert bad.status == S.NOT_VERIFIABLE
    assert one(val("potassium", 5.8, "mmol/L", observed_at="2026-01-01T08:00:00Z", selector="any"),
               k_series).status == S.NOT_VERIFIABLE
    assert one(val("potassium", 5.8, "mmol/L", selector="at"), k_series).status == S.NOT_VERIFIABLE
    assert one(val("potassium", 5.8, "mmol/L", selector="median"), k_series).status == S.NOT_VERIFIABLE
    assert one(val("potassium", 5.8, "mmol/L", observed_at="2026-01-01T08:00:00Z",
                   window_start="2026-01-01T07:00:00Z"), k_series).status == S.NOT_VERIFIABLE


def test_old_normal_vs_new_abnormal():
    e = [rec("old", "potassium", 4.0, "mmol/L", "2025-12-01T08:00:00Z"),
         rec("new", "potassium", 6.1, "mmol/L", "2026-01-01T08:00:00Z")]
    r = one(val("potassium", 4.0, "mmol/L"), e)
    assert r.status == S.CONTRADICTED
    assert "OUTDATED_VALUE_MATCH" in r.flags
    assert r.evidence_used[0]["record_id"] == "new"
