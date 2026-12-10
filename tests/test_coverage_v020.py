"""0.2.0 coverage: common blood tests that MIMIC-IV 3.1 showed were missing (MCV/MCH/MCHC/RDW, PT/PTT, eGFR,
differential counts, enzymes, lipids, ...), MIMIC label spellings, and the units they use.

Safety properties checked alongside coverage:
* percent and absolute differential counts are different concepts and never compared;
* eGFR equations (MDRD vs CKD-EPI) are different concepts; a bare "eGFR" stays unregistered;
* one-letter serum indices (H, I, L) stay unregistered;
* every new unit converts only inside its own dimension.
"""
import pytest
from conftest import S, rec, val

from medtrace import Auditor, default_registry
from medtrace.units import UnitError, parse_unit

T = "2026-01-01T08:00:00Z"
AS_OF = "2026-01-01T12:00:00Z"

MIMIC_LABELS = {
    "MCV": "mcv", "MCH": "mch", "MCHC": "mchc", "RDW": "rdw", "RDW-SD": "rdw sd",
    "PT": "pt", "PTT": "ptt",
    "Estimated GFR (MDRD equation)": "egfr mdrd",
    "Estimated GFR (CKD- EPI Refit)": "egfr ckd epi 2021",
    "Lymphocytes": "lymphocytes", "Neutrophils": "neutrophils", "Monocytes": "monocytes",
    "Eosinophils": "eosinophils", "Basophils": "basophils",
    "Absolute Lymphocyte Count": "absolute lymphocyte count",
    "Absolute Neutrophil Count": "absolute neutrophil count",
    "Absolute Monocyte Count": "absolute monocyte count",
    "Absolute Eosinophil Count": "absolute eosinophil count",
    "Absolute Basophil Count": "absolute basophil count",
    "Alanine Aminotransferase (ALT)": "alt", "Asparate Aminotransferase (AST)": "ast",
    "Aspartate Aminotransferase (AST)": "ast",
    "Lactate Dehydrogenase (LD)": "ldh", "Creatine Kinase (CK)": "ck", "Creatine Kinase, MB Isoenzyme": "ck mb",
    "Lipase": "lipase", "Amylase": "amylase", "Gamma Glutamyltransferase": "ggt",
    "Bilirubin, Direct": "direct bilirubin", "Protein, Total": "total protein",
    "Fibrinogen, Functional": "fibrinogen", "Base Excess": "base excess", "Calculated Total CO2": "total co2",
    "Iron": "iron", "Transferrin": "transferrin", "Vitamin B12": "vitamin b12", "Folate": "folate",
    "Cholesterol, Total": "total cholesterol", "Cholesterol, HDL": "hdl cholesterol",
    "Cholesterol, LDL, Calculated": "ldl cholesterol", "% Hemoglobin A1c": "hba1c",
    "Osmolality, Measured": "serum osmolality", "Sedimentation Rate": "esr",
    "Reticulocyte Count, Automated": "reticulocytes",
}


@pytest.mark.parametrize("label,cid", sorted(MIMIC_LABELS.items()))
def test_mimic_labels_resolve(label, cid):
    assert default_registry().lookup(label).id == cid


@pytest.mark.parametrize("name", ["H", "I", "L", "eGFR", "GFR", "Estimated GFR", "Estimated GFR (CKD-EPI)", "BE"])
def test_ambiguous_names_stay_unregistered(name):
    assert default_registry().lookup(name) is None


@pytest.mark.parametrize("unit,dim", [
    ("fL", "volume"), ("um3", "volume"), ("pg", "mass"), ("mL/min/1.73m2", "normalized_clearance"),
    ("mL/min/1.73 m2", "normalized_clearance"), ("mm/hr", "sedimentation_rate"), ("mOsm/kg", "osmolality"),
    ("sec", "time"),
])
def test_new_units(unit, dim):
    assert parse_unit(unit).dimension == dim


def test_new_units_do_not_cross_dimensions():
    from medtrace.units import convert
    reg = default_registry()
    with pytest.raises(UnitError):
        convert(1.0, parse_unit("fL"), parse_unit("pg"), reg.lookup("mcv"))
    with pytest.raises(UnitError):
        convert(1.0, parse_unit("mL/min/1.73m2"), parse_unit("mL/h"), None)
    assert convert(90.0, parse_unit("fL"), parse_unit("um3"), reg.lookup("mcv")) == pytest.approx(90.0)


def audit(claims, records):
    return Auditor().verify(claims, records, patient_id="P1", as_of=AS_OF)


@pytest.mark.parametrize("concept,record_value,record_unit,claim_value,claim_unit,expected", [
    ("MCV", "92", "fL", 92, "fL", S.SUPPORTED),
    ("MCV", "92", "fL", 82, "fL", S.CONTRADICTED),
    ("MCH", "30.1", "pg", 30.1, "pg", S.SUPPORTED),
    ("MCHC", "33.4", "g/dL", 334, "g/L", S.SUPPORTED),
    ("MCHC", "33.4", "g/dL", 33.4, "g/L", S.CONTRADICTED),
    ("RDW", "14.2", "%", 14.2, "%", S.SUPPORTED),
    ("PT", "13.1", "sec", 13.1, "s", S.SUPPORTED),
    ("PTT", "31.0", "sec", 45, "s", S.CONTRADICTED),
    ("Estimated GFR (MDRD equation)", "54", "mL/min/1.73m2", 54, "mL/min/1.73m2", S.SUPPORTED),
    ("Alanine Aminotransferase (ALT)", "40", "IU/L", 40, "U/L", S.SUPPORTED),
    ("Asparate Aminotransferase (AST)", "38", "IU/L", 83, "U/L", S.CONTRADICTED),
    ("Lymphocytes", "18.2", "%", 18.2, "%", S.SUPPORTED),
    ("Absolute Neutrophil Count", "4.81", "K/uL", 4.81, "10^9/L", S.SUPPORTED),
    ("Base Excess", "-3", "mEq/L", -3, "mmol/L", S.SUPPORTED),
    ("Fibrinogen, Functional", "350", "mg/dL", 3.5, "g/L", S.SUPPORTED),
    ("Cholesterol, LDL, Calculated", "100", "mg/dL", 2.59, "mmol/L", S.SUPPORTED),
    ("Sedimentation Rate", "22", "mm/hr", 22, "mm/h", S.SUPPORTED),
    ("Osmolality, Measured", "290", "mOsm/kg", 290, "mOsm/kg", S.SUPPORTED),
])
def test_verification_on_new_concepts(concept, record_value, record_unit, claim_value, claim_unit, expected):
    r = audit([val(concept, claim_value, claim_unit)], [rec("r1", concept, record_value, record_unit, T)])[0]
    assert r.status == expected, (r.status, r.reason)


def test_percent_and_absolute_differentials_are_never_compared():
    records = [rec("r1", "Lymphocytes", "18.2", "%", T), rec("r2", "Absolute Lymphocyte Count", "1.20", "K/uL", T)]
    # an absolute value written against the percent concept is not supported by the absolute record
    r = audit([val("Lymphocytes", 1.2, "K/uL")], records)[0]
    assert r.status != S.SUPPORTED
    r = audit([val("Absolute Lymphocyte Count", 18.2, "%")], records)[0]
    assert r.status != S.SUPPORTED
    r = audit([val("Absolute Lymphocyte Count", 1.2, "K/uL")], records)[0]
    assert r.status == S.SUPPORTED


def test_egfr_equations_are_never_compared():
    records = [rec("r1", "Estimated GFR (MDRD equation)", "54", "mL/min/1.73m2", T)]
    r = audit([val("Estimated GFR (CKD-EPI)", 54, "mL/min/1.73m2")], records)[0]
    assert r.status == S.INSUFFICIENT_EVIDENCE
    r = audit([val("eGFR", 54, "mL/min/1.73m2")], records)[0]
    assert r.status != S.SUPPORTED


def test_text_claims_on_new_concepts():
    records = [rec("r1", "MCV", "92", "fL", T), rec("r2", "PT", "13.1", "sec", T)]
    out = Auditor().verify([{"claim_id": "a", "kind": "text", "text": "MCV is 92 fL"},
                            {"claim_id": "b", "kind": "text", "text": "PT is 15.0 s"}],
                           records, patient_id="P1", as_of=AS_OF)
    assert [r.status for r in out] == [S.SUPPORTED, S.CONTRADICTED]


def test_registry_has_no_alias_collisions():
    seen = {}
    for c in default_registry().concepts():
        for name in (c.id, *c.aliases):
            from medtrace.concepts import normalize_concept_text
            key = normalize_concept_text(name)
            assert seen.setdefault(key, c.id) == c.id, f"{key!r} used by {seen[key]} and {c.id}"
