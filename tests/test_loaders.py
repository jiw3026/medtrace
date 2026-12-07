"""File input: JSON / JSONL / CSV, field maps and malformed inputs."""
import json

import pytest
from conftest import S

from medtrace import MIMIC_IV_LABEVENTS_FIELD_MAP, Auditor, InputError, load_claims, load_evidence

CSV = ("record_id,patient_id,encounter_id,concept,value,unit,measured_at,available_at,source\n"
       "r1,P1,E1,potassium,5.8,mmol/L,2026-01-01T08:00:00Z,,lab\n")


def write(tmp_path, name, text, encoding="utf-8"):
    p = tmp_path / name
    p.write_bytes(text.encode(encoding))
    return p


def test_csv_round_trip(tmp_path):
    ev = load_evidence(write(tmp_path, "e.csv", CSV))
    assert ev[0]["value"] == "5.8" and ev[0]["available_at"] == ""
    rep = Auditor().verify([{"concept": "potassium", "value": 5.8, "unit": "mmol/L"}], ev, patient_id="P1",
                           as_of="2026-01-01T12:00:00Z")
    assert rep[0].status == S.SUPPORTED


def test_csv_with_bom_and_crlf(tmp_path):
    p = write(tmp_path, "e.csv", "﻿" + CSV.replace("\n", "\r\n"))
    ev = load_evidence(p)
    assert "record_id" in ev[0] and ev[0]["source"] == "lab"


def test_tsv_and_jsonl(tmp_path):
    p = write(tmp_path, "e.tsv", CSV.replace(",", "\t"))
    assert load_evidence(p)[0]["concept"] == "potassium"
    lines = "\n".join(json.dumps(x) for x in [{"concept": "potassium", "value": 1}, {"concept": "sodium", "value": 2}])
    assert len(load_evidence(write(tmp_path, "e.jsonl", lines + "\n\n"))) == 2


def test_json_shapes(tmp_path):
    arr = [{"concept": "potassium", "value": 5.8}]
    assert load_evidence(write(tmp_path, "a.json", json.dumps(arr))) == arr
    assert load_evidence(write(tmp_path, "b.json", json.dumps({"evidence": arr}))) == arr
    assert load_claims(write(tmp_path, "c.json", json.dumps({"claims": arr}))) == arr


def test_csv_claims(tmp_path):
    p = write(tmp_path, "c.csv", "claim_id,type,concept,value,unit,observed_at,window_start,direction,threshold\n"
                                 "c1,value,potassium,5.8,mmol/L,,,,\n"
                                 "c2,trend,creatinine,,,,,increasing,\n")
    claims = load_claims(p)
    ev = [{"record_id": "r", "patient_id": "P1", "concept": "potassium", "value": 5.8, "unit": "mmol/L",
           "measured_at": "2026-01-01T08:00:00Z"}]
    rep = Auditor().verify(claims, ev, patient_id="P1", as_of="2026-01-01T12:00:00Z")
    assert rep["c1"].status == S.SUPPORTED
    assert rep["c2"].status == S.INSUFFICIENT_EVIDENCE


@pytest.mark.parametrize("name,text,match", [
    ("bad.json", "{not json", "invalid JSON at line 1"),
    ("nan.json", '[{"concept": "k", "value": NaN}]', "NaN"),
    ("scalar.json", "42", "expected a JSON array"),
    ("items.json", "[1, 2]", "item 0"),
    ("obj.json", '{"foo": []}', "must contain one of"),
    ("bad.jsonl", '{"a": 1}\n{oops\n', "line 2"),
    ("list.jsonl", "[1]\n", "not a JSON object"),
    ("ragged.csv", "concept,value\npotassium,5.8,extra\n", "more fields"),
    ("short.csv", "concept,value,unit\npotassium,5.8\n", "fewer fields"),
    ("dup.csv", "concept,value,value\nk,1,2\n", "duplicate column"),
    ("quote.csv", 'concept,value\n"potassium,5.8\n', "malformed CSV"),
    ("nocol.csv", "foo,bar\n1,2\n", "neither a 'concept'"),
    ("noval.csv", "concept,bar\nk,2\n", "no 'value' column"),
    ("data.xlsx", "x", "cannot infer format"),
])
def test_malformed(tmp_path, name, text, match):
    with pytest.raises(InputError, match=match):
        load_evidence(write(tmp_path, name, text))


def test_not_utf8(tmp_path):
    p = tmp_path / "latin.csv"
    p.write_bytes("concept,value\nk\xe9,1\n".encode("latin-1"))
    with pytest.raises(InputError, match="UTF-8"):
        load_evidence(p)


def test_missing_file_and_directory(tmp_path):
    with pytest.raises(InputError, match="not found"):
        load_evidence(tmp_path / "nope.csv")
    with pytest.raises(InputError, match="directory"):
        load_evidence(tmp_path)


def test_empty_files(tmp_path):
    assert load_evidence(write(tmp_path, "e.csv", "")) == []
    assert load_evidence(write(tmp_path, "e.json", "[]")) == []
    assert load_claims(write(tmp_path, "c.jsonl", "")) == []
    rep = Auditor().verify([], [], patient_id="P1")
    assert len(rep) == 0 and "no claims supplied" in rep.metadata["warnings"]


def test_field_map_mimic(tmp_path):
    text = ("labevent_id,subject_id,hadm_id,itemid,label,valuenum,valueuom,charttime,storetime,flag\n"
            "1,10001,20001,50971,Potassium,5.8,mEq/L,2026-01-01 08:00:00,2026-01-01 08:40:00,abnormal\n")
    ev = load_evidence(write(tmp_path, "lab.csv", text), field_map=MIMIC_IV_LABEVENTS_FIELD_MAP)
    assert ev[0]["patient_id"] == "10001" and ev[0]["measured_at"] == "2026-01-01 08:00:00"
    aud = Auditor(assume_timezone="UTC", include_metadata=True)
    rep = aud.verify([{"concept": "potassium", "value": 5.8, "unit": "mmol/L"}], ev,
                     patient_id=10001, encounter_id=20001, as_of="2026-01-01T12:00:00Z")
    assert rep[0].status == S.SUPPORTED
    assert rep[0].evidence_used[0]["metadata"]["flag"] == "abnormal"


def test_field_map_invalid_target(tmp_path):
    with pytest.raises(InputError, match="not a schema field"):
        load_evidence(write(tmp_path, "e.csv", CSV), field_map={"concept": "analyte"})


def test_format_override(tmp_path):
    p = write(tmp_path, "evidence.txt", CSV)
    assert load_evidence(p, fmt="csv")[0]["concept"] == "potassium"
    with pytest.raises(InputError):
        load_evidence(p, fmt="xml")


def test_pandas_dataframe_input():
    pd = pytest.importorskip("pandas")
    df = pd.DataFrame([
        {"record_id": "a", "patient_id": 1, "encounter_id": float("nan"), "concept": "potassium", "value": 5.8,
         "unit": "mmol/L", "measured_at": pd.Timestamp("2026-01-01T08:00:00Z")},
        {"record_id": "b", "patient_id": 2, "encounter_id": 3.0, "concept": "potassium", "value": float("nan"),
         "unit": "mmol/L", "measured_at": pd.NaT},
    ])
    rep = Auditor().verify(pd.DataFrame([{"concept": "potassium", "value": 5.8, "unit": "mmol/L"}]), df,
                           patient_id="1", as_of="2026-01-01T12:00:00Z")
    assert rep[0].status == S.SUPPORTED


def test_evidence_types():
    with pytest.raises(TypeError):
        Auditor().verify([], "evidence.csv", patient_id="P1")
    rep = Auditor().verify([{"concept": "potassium", "value": 5.8, "unit": "mmol/L"}],
                           [42, None, {"concept": "potassium"}], patient_id="P1")
    assert rep[0].status == S.INSUFFICIENT_EVIDENCE
