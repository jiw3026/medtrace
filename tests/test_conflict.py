"""Conflict detection, duplicates and rule interactions."""
from conftest import S, one, rec, run, val

T = "2026-01-01T08:00:00Z"


def test_same_time_conflict():
    e = [rec("a", "sodium", 138, "mmol/L", T), rec("b", "sodium", 141, "mmol/L", T, source="poc")]
    r = one(val("sodium", 138, "mmol/L"), e)  # supported by one record, contradicted by the other
    assert r.status == S.CONFLICTING_EVIDENCE
    assert {x["record_id"] for x in r.evidence_used} == {"a", "b"}
    assert {x["source"] for x in r.evidence_used} == {"lab", "poc"}
    # a claim contradicted by *both* records is contradicted (conflict flagged)
    r2 = one(val("sodium", 120, "mmol/L"), e)
    assert r2.status == S.CONTRADICTED and "CONFLICTING_RECORDS" in r2.flags
    # a claim satisfied by both records is supported (conflict flagged)
    r3 = one(val("sodium", 130, "mmol/L", comparator=">"), e)
    assert r3.status == S.SUPPORTED and "CONFLICTING_RECORDS" in r3.flags


def test_exact_duplicates_are_not_conflicts():
    e = [rec("a", "sodium", 138, "mmol/L", T), rec("a", "sodium", 138, "mmol/L", T)]
    rep = run([val("sodium", 138, "mmol/L")], e)
    assert rep[0].status == S.SUPPORTED
    assert "duplicate_record" in rep[0].excluded
    assert rep.data_issues["counts"]["duplicate_record"] == 1


def test_same_value_different_ids_consistent():
    e = [rec("a", "sodium", 138, "mmol/L", T), rec("b", "sodium", "138.0", "mEq/L", T)]
    assert one(val("sodium", 138, "mmol/L"), e).status == S.SUPPORTED


def test_duplicate_id_with_different_content():
    e = [rec("a", "sodium", 138, "mmol/L", T), rec("a", "sodium", 150, "mmol/L", T)]
    rep = run([val("sodium", 138, "mmol/L")], e)
    assert rep[0].status == S.CONFLICTING_EVIDENCE
    assert rep.data_issues["counts"]["duplicate_record_id"] == 1


def test_converted_values_consistent_within_precision():
    e = [rec("a", "glucose", 99, "mg/dL", T), rec("b", "glucose", 5.5, "mmol/L", T)]
    assert one(val("glucose", 99, "mg/dL"), e).status == S.SUPPORTED


def test_conflict_at_older_time_does_not_block_latest():
    e = [rec("a", "sodium", 130, "mmol/L", "2026-01-01T01:00:00Z"),
         rec("b", "sodium", 150, "mmol/L", "2026-01-01T01:00:00Z"),
         rec("c", "sodium", 140, "mmol/L", T)]
    assert one(val("sodium", 140, "mmol/L"), e).status == S.SUPPORTED


def test_any_selector_with_conflicted_match():
    w = dict(selector="any", window_start="2026-01-01T00:00:00Z")
    e = [rec("a", "sodium", 130, "mmol/L", "2026-01-01T01:00:00Z"),
         rec("b", "sodium", 150, "mmol/L", "2026-01-01T01:00:00Z"),
         rec("c", "sodium", 140, "mmol/L", T)]
    assert one(val("sodium", 130, "mmol/L", **w), e).status == S.CONFLICTING_EVIDENCE
    assert one(val("sodium", 140, "mmol/L", **w), e).status == S.SUPPORTED
    assert one(val("sodium", 120, "mmol/L", **w), e).status == S.CONTRADICTED


def test_all_selector_with_conflict():
    w = dict(selector="all", window_start="2026-01-01T00:00:00Z")
    e = [rec("a", "sodium", 140, "mmol/L", "2026-01-01T01:00:00Z"),
         rec("b", "sodium", 141, "mmol/L", "2026-01-01T01:00:00Z"),
         rec("c", "sodium", 140, "mmol/L", T)]
    assert one(val("sodium", 140, "mmol/L", **w), e).status == S.CONFLICTING_EVIDENCE
    assert one(val("sodium", 139, "mmol/L", comparator=">", **w), e).status == S.SUPPORTED
    assert one(val("sodium", 145, "mmol/L", comparator=">", **w), e).status == S.CONTRADICTED


def test_observed_at_conflict():
    e = [rec("a", "sodium", 138, "mmol/L", T), rec("b", "sodium", 141, "mmol/L", T)]
    assert one(val("sodium", 138, "mmol/L", observed_at=T), e).status == S.CONFLICTING_EVIDENCE


def test_identity_rule_precedes_numeric_rule():
    # numbers match, but the claim names another patient -> identity wins
    e = [rec("a", "sodium", 138, "mmol/L", T)]
    r = one(val("sodium", 138, "mmol/L", patient_id="P9"), e)
    assert r.status == S.CONTRADICTED and r.rule == "identity.patient"


def test_temporal_rule_precedes_numeric_rule():
    e = [rec("a", "sodium", 138, "mmol/L", "2026-01-01T13:00:00Z")]
    r = one(val("sodium", 138, "mmol/L", observed_at="2026-01-01T13:00:00Z"), e)
    assert r.status == S.CONTRADICTED and r.rule == "temporal.claim_after_as_of"


def test_mixed_batch_partial_verification():
    e = [rec("a", "sodium", 138, "mmol/L", T)]
    claims = [val("sodium", 138, "mmol/L", cid="ok"), "Sodium is probably fine",
              {"claim_id": "weird", "kind": "diagnosis", "concept": "sepsis"},
              val("albumin", 3, "g/dL", cid="none"), 12345]
    rep = run(claims, e)
    st = {r.claim_id: r.status for r in rep}
    assert st == {"ok": S.SUPPORTED, "claim-2": S.NOT_VERIFIABLE, "weird": S.NOT_VERIFIABLE,
                  "none": S.INSUFFICIENT_EVIDENCE, "claim-5": S.NOT_VERIFIABLE}


def test_every_result_has_reason_rule_and_checks():
    e = [rec("a", "sodium", 138, "mmol/L", T)]
    rep = run([val("sodium", 138, "mmol/L"), val("sodium", 1, "mmol/L", cid="x"), "garbage"], e)
    for r in rep:
        assert r.reason and r.rule and r.checks
        assert all({"rule", "outcome", "message"} <= set(c) for c in r.checks)
