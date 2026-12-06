"""Identity verification: patient and encounter mix-ups."""
from conftest import S, one, rec, run, val

from medtrace import Auditor

T = "2026-01-01T08:00:00Z"


def test_other_patient_data_never_supports():
    e = [rec("x", "potassium", 5.8, "mmol/L", T, pid="P2")]
    r = one(val("potassium", 5.8, "mmol/L"), e)
    assert r.status == S.INSUFFICIENT_EVIDENCE
    assert "POSSIBLE_PATIENT_MIXUP" in r.flags
    assert r.details["matching_other_patient_record_ids"] == ["x"]


def test_mixup_flag_when_contradicted():
    e = [rec("mine", "potassium", 4.0, "mmol/L", T), rec("theirs", "potassium", 5.8, "mmol/L", T, pid="P2")]
    r = one(val("potassium", 5.8, "mmol/L"), e)
    assert r.status == S.CONTRADICTED and "POSSIBLE_PATIENT_MIXUP" in r.flags
    assert [x["record_id"] for x in r.evidence_used] == ["mine"]


def test_claim_patient_mismatch():
    e = [rec("x", "potassium", 5.8, "mmol/L", T)]
    r = one(val("potassium", 5.8, "mmol/L", patient_id="P2"), e)
    assert r.status == S.CONTRADICTED and r.rule == "identity.patient"


def test_claim_patient_id_type_normalisation():
    e = [rec("x", "potassium", 5.8, "mmol/L", T, pid=1001)]
    assert one(val("potassium", 5.8, "mmol/L", patient_id="1001"), e, patient_id=1001.0).status == S.SUPPORTED


def test_batch_mode_requires_patient_on_claim():
    e = [rec("x", "potassium", 5.8, "mmol/L", T)]
    rep = run([val("potassium", 5.8, "mmol/L"), val("potassium", 5.8, "mmol/L", cid="c2", patient_id="P1")],
              e, patient_id=None)
    assert rep[0].status == S.NOT_VERIFIABLE and rep[0].rule == "identity.patient"
    assert rep[1].status == S.SUPPORTED


def test_records_without_patient_never_used():
    e = [rec("x", "potassium", 5.8, "mmol/L", T, pid=None)]
    rep = run([val("potassium", 5.8, "mmol/L")], e)
    assert rep[0].status == S.INSUFFICIENT_EVIDENCE
    assert rep.data_issues["counts"] == {}  # issues are reported per target patient
    rep_all = Auditor().verify([val("potassium", 5.8, "mmol/L", patient_id="P1")], e, as_of=None)
    assert rep_all.data_issues["counts"]["missing_patient_id"] == 1


def test_encounter_restriction():
    e = [rec("old", "hemoglobin", 13.5, "g/dL", "2025-06-01T10:00:00Z", enc="E0"),
         rec("cur", "hemoglobin", 9.8, "g/dL", T, enc="E1")]
    r = one(val("hemoglobin", 13.5, "g/dL"), e, encounter_id="E1")
    assert r.status == S.CONTRADICTED and "POSSIBLE_ENCOUNTER_MIXUP" in r.flags
    r2 = one(val("hemoglobin", 13.5, "g/dL", observed_at="2025-06-01T10:00:00Z"), e, encounter_id="E1")
    assert r2.status == S.INSUFFICIENT_EVIDENCE and "other_encounter" in r2.excluded
    # without restriction the latest (E1) record decides
    assert one(val("hemoglobin", 9.8, "g/dL"), e).status == S.SUPPORTED


def test_claim_encounter_mismatch():
    e = [rec("cur", "hemoglobin", 9.8, "g/dL", T, enc="E1")]
    r = one(val("hemoglobin", 9.8, "g/dL", encounter_id="E0"), e, encounter_id="E1")
    assert r.status == S.CONTRADICTED and r.rule == "identity.encounter"


def test_claim_level_encounter_restriction():
    e = [rec("a", "hemoglobin", 13.5, "g/dL", "2025-06-01T10:00:00Z", enc="E0"),
         rec("b", "hemoglobin", 9.8, "g/dL", T, enc="E1")]
    assert one(val("hemoglobin", 13.5, "g/dL", encounter_id="E0"), e).status == S.SUPPORTED


def test_record_with_unknown_encounter_excluded_when_restricted():
    e = [rec("a", "hemoglobin", 9.8, "g/dL", T, enc=None)]
    r = one(val("hemoglobin", 9.8, "g/dL"), e, encounter_id="E1")
    assert r.status == S.INSUFFICIENT_EVIDENCE and "encounter_unknown" in r.excluded


def test_mixup_detection_with_unit_conversion_and_tolerance():
    e = [rec("mine", "glucose", 150, "mg/dL", T),
         rec("theirs", "glucose", 99, "mg/dL", T, pid="P2"),
         rec("far", "glucose", 300, "mg/dL", T, pid="P3")]
    r = one(val("glucose", 5.5, "mmol/L"), e)
    assert r.status == S.CONTRADICTED
    assert r.details["matching_other_patient_record_ids"] == ["theirs"]
    r2 = one(val("glucose", 100, "mg/dL", tolerance_abs=2), e)
    assert r2.details["matching_other_patient_record_ids"] == ["theirs"]
    r3 = one(val("glucose", 100, "mg/dL", tolerance_rel=0.02), e)
    assert r3.details["matching_other_patient_record_ids"] == ["theirs"]


def test_mixup_not_flagged_for_inequality_claims():
    e = [rec("mine", "glucose", 150, "mg/dL", T), rec("theirs", "glucose", 50, "mg/dL", T, pid="P2")]
    r = one(val("glucose", 100, "mg/dL", comparator="<"), e)
    assert r.status == S.CONTRADICTED and "POSSIBLE_PATIENT_MIXUP" not in r.flags


def test_mixup_custom_concept_linear_scan():
    e = [rec("mine", "foo", 1, "mg/L", T), rec("theirs", "foo", 7, "mg/L", T, pid="P2")]
    r = one(val("foo", 7, "mg/L"), e)
    assert "POSSIBLE_PATIENT_MIXUP" in r.flags
