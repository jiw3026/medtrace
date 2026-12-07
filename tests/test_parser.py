"""Limited natural-language parsing must never produce partial interpretations."""
import pytest
from conftest import S, rec, run

from medtrace import parse_claim_text, split_sentences

T = "2026-01-01T08:00:00Z"


@pytest.mark.parametrize("text,concept,value,unit,cmp", [
    ("Potassium is 5.8 mmol/L", "potassium", "5.8", "mmol/L", "="),
    ("The latest potassium was 5.8 mmol/L.", "potassium", "5.8", "mmol/L", "="),
    ("K 5.8 mEq/L", "potassium", "5.8", "mEq/L", "="),
    ("Lactate above 2 mmol/L", "lactate", "2", "mmol/L", ">"),
    ("Serum creatinine: 1.4 mg/dL", "creatinine", "1.4", "mg/dL", "="),
    ("Heart rate is 110 bpm", "heart rate", "110", "bpm", "="),
    ("SBP less than 90 mm Hg", "systolic blood pressure", "90", "mm Hg", "<"),
    ("INR is 1.3", "inr", "1.3", None, "="),
    ("white blood cell count is 12.1 x10^9/L", "wbc", "12.1", "x10^9/L", "="),
])
def test_value_sentences(text, concept, value, unit, cmp):
    c, why = parse_claim_text(text)
    assert c is not None, why
    assert (c.kind, c.concept, c.value, c.unit, c.comparator) == ("value", concept, value, unit, cmp)


@pytest.mark.parametrize("text,direction", [
    ("Creatinine increased", "increasing"), ("WBC is decreasing", "decreasing"),
    ("The lactate has risen", "increasing"), ("Hemoglobin dropped", "decreasing"),
    ("platelet count went down", "decreasing"),
])
def test_trend_sentences(text, direction):
    c, why = parse_claim_text(text)
    assert c is not None, why
    assert c.kind == "trend" and c.direction == direction


@pytest.mark.parametrize("text", [
    "", "   ", "Potassium is not 5.8 mmol/L", "No potassium was measured", "Potassium might be 5.8 mmol/L",
    "Potassium is 5.8 mmol/L and sodium is 140 mmol/L", "Creatinine rose from 1.0 to 1.6 mg/dL",
    "Potassium is high", "Potassium is 5.8 bananas", "Frobnicase is 5 U/L", "Patient has sepsis",
    "Potassium is about 5.8 mmol/L", "Potassium is 5.8 mmol/L. Sodium is 140 mmol/L",
    "Potassium is 5.8 mmol/L, which is high", "Creatinine is not increasing", "x" * 500,
    "Potassium was 5.8 mmol/L yesterday",
])
def test_unsupported_sentences_rejected(text):
    c, why = parse_claim_text(text)
    assert c is None and why


def test_unsupported_text_never_supported():
    e = [rec("a", "potassium", 5.8, "mmol/L", T)]
    rep = run(["Potassium might be 5.8 mmol/L", "Potassium is 5.8 mmol/L and sodium is 140 mmol/L"], e)
    assert all(r.status == S.NOT_VERIFIABLE for r in rep)
    assert all(r.rule == "parse.text" for r in rep)


def test_parsed_text_verified_and_flagged():
    e = [rec("a", "potassium", 5.8, "mmol/L", T)]
    rep = run([{"claim_id": "x", "kind": "text", "text": "Potassium is 5.8 mmol/L", "observed_at": T}], e)
    assert rep[0].status == S.SUPPORTED and "PARSED_FROM_TEXT" in rep[0].flags
    assert rep[0].claim["observed_at"] == T and rep[0].claim["text"] == "Potassium is 5.8 mmol/L"


def test_text_without_unit_not_verifiable():
    e = [rec("a", "potassium", 5.8, "mmol/L", T)]
    assert run(["Potassium is 5.8"], e)[0].status == S.NOT_VERIFIABLE


def test_split_sentences_keeps_decimals():
    assert split_sentences("K is 5.8 mmol/L. Na is 140 mmol/L; Cr increased") == \
        ["K is 5.8 mmol/L", "Na is 140 mmol/L", "Cr increased"]


def test_non_string_text():
    assert parse_claim_text(None)[0] is None  # type: ignore[arg-type]


def test_negation_guard_reason():
    # the negation guard is a first line of defence (the grammar would also reject these);
    # assert the guard itself fires so that removing it is detected
    for text in ("Potassium is not 5.8 mmol/L", "Creatinine hasn't increased", "No potassium 5.8 mmol/L"):
        assert parse_claim_text(text) == (None, "negation is not supported")
