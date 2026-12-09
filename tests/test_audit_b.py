"""Regression tests for independent audit B (packaging, security, exceptions, usability)."""
import io
import json
import sys

import pytest
from conftest import AS_OF, S, one, rec, val

from medtrace import Auditor, InputError, load_claims, load_evidence, load_example
from medtrace.cli import main
from medtrace.schema import NumberParseError, parse_number

T = "2026-01-01T08:00:00Z"


def w(tmp_path, name, text):
    p = tmp_path / name
    p.write_text(text, encoding="utf-8", newline="")
    return p


# B1 duplicate header differing by whitespace (also audit A6b)
def test_B1_whitespace_duplicate_header(tmp_path):
    p = w(tmp_path, "h.csv", "record_id,patient_id,concept,value,unit,measured_at, value\n"
                             "r,P1,potassium,5.8,mmol/L,2026-01-01T08:00:00Z,999\n")
    with pytest.raises(InputError, match="duplicate"):
        load_evidence(p)


def test_B1_empty_header_name(tmp_path):
    with pytest.raises(InputError, match="empty column name"):
        load_evidence(w(tmp_path, "e.csv", "concept,value,\npotassium,5,\n"))


# B2 line splitting
def test_B2_multiline_quoted_cell(tmp_path):
    p = w(tmp_path, "m.csv", 'concept,value,comments\npotassium,5.8,"line one\nline two"\n')
    assert load_evidence(p)[0]["comments"] == "line one\nline two"


@pytest.mark.parametrize("ch", [" ", "\x85", "\x0c", "\x1c"])
def test_B2_unicode_line_separators_preserved(tmp_path, ch):
    p = w(tmp_path, "u.csv", f'concept,value,note\npotassium,5.8,"a{ch}b"\npotassium,5.9,c{ch}d\n')
    rows = load_evidence(p)
    assert [r["note"] for r in rows] == [f"a{ch}b", f"c{ch}d"]


def test_B2_jsonl_with_u2028(tmp_path):
    p = w(tmp_path, "e.jsonl", json.dumps({"concept": "potassium", "value": 1, "note": "a b"},
                                          ensure_ascii=False) + "\r\n")
    assert load_evidence(p)[0]["note"] == "a b"


def test_B2_large_cell(tmp_path):
    p = w(tmp_path, "big.csv", "concept,value,note\npotassium,5.8," + "x" * 300_000 + "\n")
    assert len(load_evidence(p)[0]["note"]) == 300_000


# B3 NaN / NA in claim and evidence fields
def test_B3_nan_claim_fields_are_missing():
    e = [rec("a", "creatinine", 1.0, "mg/dL", "2026-01-01T01:00:00Z"),
         rec("b", "creatinine", 2.0, "mg/dL", "2026-01-01T02:00:00Z")]
    nan = float("nan")
    c = {"claim_id": nan, "kind": "trend", "concept": "creatinine", "direction": "increasing", "unit": nan,
         "comparator": nan, "selector": nan, "value": nan, "observed_at": nan, "trend_method": nan}
    rep = Auditor().verify([c, dict(c)], e, patient_id="P1", as_of=AS_OF)
    assert [r.status for r in rep] == [S.SUPPORTED, S.SUPPORTED]
    assert rep[0].claim_id != rep[1].claim_id


def test_B3_pandas_dataframe_claims_match_list():
    pd = pytest.importorskip("pandas")
    ex = load_example()
    as_list = [r.status for r in Auditor().verify(**ex)]
    ex["claims"] = pd.DataFrame(ex["claims"])
    assert [r.status for r in Auditor().verify(**ex)] == as_list


def test_B3_pd_NA_never_raises():
    pd = pytest.importorskip("pandas")
    e = [rec("a", "potassium", 5.8, pd.NA, T)]
    r = one(val("potassium", 5.8, "mmol/L", comparator=pd.NA), e)
    assert r.status == S.INSUFFICIENT_EVIDENCE


# B4 overflow
def test_B4_huge_integers():
    with pytest.raises(NumberParseError):
        parse_number(10 ** 400)
    r = one(val("potassium", 10 ** 400, "mmol/L"), [rec("a", "potassium", 10 ** 400, "mmol/L", T)])
    assert r.status == S.NOT_VERIFIABLE
    assert one(val("potassium", 5.8, "mmol/L", tolerance_abs=10 ** 400),
               [rec("a", "potassium", 5.8, "mmol/L", T)]).status == S.NOT_VERIFIABLE
    with pytest.raises(ValueError):
        Auditor(observed_at_tolerance_minutes=1e20)


# B5 CLI errors: clean message, exit 2 (never a traceback with exit 1)
def test_B5_cli_unwritable_outputs(tmp_path, capsys):
    main(["example", "--out", str(tmp_path / "ex")])
    c, e = str(tmp_path / "ex" / "example_claims.json"), str(tmp_path / "ex" / "example_evidence.csv")
    base = ["verify", c, e, "--patient-id", "P001", "-q"]
    assert main(base + ["--json", str(tmp_path)]) == 2
    (tmp_path / "file").write_text("x")
    assert main(base + ["--html", str(tmp_path / "file" / "sub" / "r.html")]) == 2
    assert main(["example", "--out", str(tmp_path / "file")]) == 2
    assert "Traceback" not in capsys.readouterr().err


def test_B5_cli_huge_int_and_deep_json(tmp_path, capsys):
    c = w(tmp_path, "c.json", '[{"concept": "potassium", "value": 1' + "0" * 400 + ', "unit": "mmol/L"}]')
    e = w(tmp_path, "e.json", '[{"patient_id": "P1", "concept": "potassium", "value": 1' + "0" * 400 + "}]")
    assert main(["verify", str(c), str(e), "--patient-id", "P1", "-q"]) == 0
    deep = w(tmp_path, "d.json", "[" * 50_000 + "]" * 50_000)
    assert main(["verify", str(deep), str(e), "--patient-id", "P1", "-q"]) == 2
    assert "Traceback" not in capsys.readouterr().err


# B6 recursion
def test_B6_deep_nesting(tmp_path):
    with pytest.raises(InputError, match="nested"):
        load_claims(w(tmp_path, "d.json", "[" * 50_000 + "]" * 50_000))
    meta = cur = {}
    for _ in range(3000):
        cur["x"] = {}
        cur = cur["x"]
    rep = Auditor().verify([val("potassium", 5.8, "mmol/L", metadata=meta)],
                           [rec("a", "potassium", 5.8, "mmol/L", T, note=meta)], patient_id="P1",
                           include_metadata=True) if False else \
        Auditor(include_metadata=True).verify([val("potassium", 5.8, "mmol/L", metadata=meta)],
                                              [rec("a", "potassium", 5.8, "mmol/L", T, note=meta)],
                                              patient_id="P1")
    assert rep[0].status == S.SUPPORTED
    json.loads(rep.to_json())
    rep.to_html()


# B10 terminal control characters
def test_B10_summary_escapes_control_chars():
    rep = Auditor().verify([val("potassium", 5.8, "mmol/L", cid="x\n[SUPPORTED] fake\x1b]0;pwn\x07\x1b[2J")],
                           [rec("a", "potassium", 1, "mmol/L", T)], patient_id="P1")
    text = rep.summary(print_output=False)
    assert "\x1b" not in text and "\x07" not in text
    assert "\n[SUPPORTED] fake" not in text


# B11 console encoding
def test_B11_summary_on_cp1252_stdout(monkeypatch):
    buf = io.TextIOWrapper(io.BytesIO(), encoding="cp1252")
    monkeypatch.setattr(sys, "stdout", buf)
    rep = Auditor().verify([val("potassium", 5.8, "mmol/L", cid="칼륨-클레임")],
                           [rec("a", "potassium", 5.8, "mmol/L", T)], patient_id="P1")
    rep.summary()  # must not raise


def test_B11_cli_parse_json_is_ascii(capsys):
    assert main(["parse", "Potassium ≥ 5.8 mmol/L"]) == 0
    out = capsys.readouterr().out
    assert json.loads(out)["text"] == "Potassium ≥ 5.8 mmol/L"
    assert out.isascii()


# B12 types
@pytest.mark.parametrize("field,value", [("comparator", {}), ("comparator", False), ("comparator", 0),
                                         ("concept", ["potassium"]), ("unit", 5), ("patient_id", ["P1"]),
                                         ("kind", 1), ("selector", ["any"])])
def test_B12_wrong_typed_claim_fields_not_verifiable(field, value):
    c = val("potassium", 5.8, "mmol/L")
    c[field] = value
    r = one(c, [rec("a", "potassium", 5.8, "mmol/L", T)])
    assert r.status == S.NOT_VERIFIABLE and r.rule == "claim.schema"


def test_B12_wrong_typed_arguments():
    a = Auditor()
    for kw in ({"patient_id": ["P1"]}, {"encounter_id": {"x": 1}}, {"patient_id": True}):
        with pytest.raises(TypeError):
            a.verify([], [], **kw)
    for bad in (b"claims", 5):
        with pytest.raises(TypeError):
            a.verify(bad, [])
    with pytest.raises(TypeError):
        a.verify([], 5)
    with pytest.raises(TypeError):
        Auditor(registry="x")
    for bad in (None, -1, "3"):
        with pytest.raises((TypeError, ValueError)):
            Auditor(max_listed_ids=bad)
    with pytest.raises(TypeError):
        a.verify_batch("abc")


def test_B12_loader_argument_types(tmp_path):
    p = w(tmp_path, "e.csv", "concept,value\npotassium,1\n")
    with pytest.raises(InputError):
        load_evidence(p, fmt=5)
    with pytest.raises(InputError):
        load_evidence(p, field_map=[("concept", "concept")])


def test_B12_evidence_wrong_typed_ids():
    rep = Auditor().verify([val("potassium", 5.8, "mmol/L")],
                           [rec("a", "potassium", 5.8, "mmol/L", T, pid=["P1"])], patient_id="P1")
    assert rep[0].status == S.INSUFFICIENT_EVIDENCE


# B13 field_map collisions
def test_B13_collisions_order_independent(tmp_path):
    from medtrace import MIMIC_IV_LABEVENTS_FIELD_MAP as M
    for header, row in (("value,valuenum,label", "HIGH,5.8,Potassium"), ("valuenum,value,label", "5.8,HIGH,Potassium")):
        ev = load_evidence(w(tmp_path, "l.csv", f"{header}\n{row}\n"), field_map=M)
        assert ev[0]["value"] == "5.8"
        assert ev[0]["source_value"] == "HIGH"
    with pytest.raises(InputError, match="same field"):
        load_evidence(w(tmp_path, "x.csv", "a,b,value\n1,2,3\n"), field_map={"a": "value", "b": "value"})
    with pytest.raises(InputError):
        load_evidence(w(tmp_path, "y.csv", "a,value\n1,2\n"), field_map={"": "concept"})


# B14 CLI usability
def test_B14_cli_format_option_and_quoting(tmp_path, capsys):
    out = tmp_path / "my demo"
    assert main(["example", "--out", str(out)]) == 0
    printed = capsys.readouterr().out
    assert f'"{out}' in printed or f"'{out}" in printed
    txt = tmp_path / "ev.txt"
    txt.write_text((out / "example_evidence.csv").read_text(encoding="utf-8"), encoding="utf-8")
    assert main(["verify", str(out / "example_claims.json"), str(txt), "--evidence-format", "csv",
                 "--patient-id", "P001", "-q"]) == 0


def test_B14_quiet_still_reports_warnings_and_empty_input_fails_gate(tmp_path, capsys):
    c = w(tmp_path, "c.json", "[]")
    e = w(tmp_path, "e.json", "[]")
    assert main(["verify", str(c), str(e), "--patient-id", "P1", "-q", "--fail-on", "CONTRADICTED"]) == 1
    assert "no claims" in capsys.readouterr().err


# D1 privacy default: metadata not copied into reports unless requested
def test_D1_metadata_excluded_by_default():
    e = [rec("a", "potassium", 5.8, "mmol/L", T, patient_name="Jane Doe")]
    rep = Auditor().verify([val("potassium", 5.8, "mmol/L")], e, patient_id="P1")
    assert "Jane Doe" not in rep.to_json()
    rep2 = Auditor(include_metadata=True).verify([val("potassium", 5.8, "mmol/L")], e, patient_id="P1")
    assert "Jane Doe" in rep2.to_json()


# D2 CSV export readable by Excel
def test_D2_csv_has_bom(tmp_path):
    rep = Auditor().verify([val("potassium", 5.8, "mmol/L", cid="칼륨")], [], patient_id="P1")
    rep.to_csv(tmp_path / "r.csv")
    assert (tmp_path / "r.csv").read_bytes().startswith(b"\xef\xbb\xbf")


def test_B6b_nesting_limit_does_not_depend_on_python_recursion(tmp_path, monkeypatch):
    import sys

    from medtrace import loaders
    monkeypatch.setattr(sys, "getrecursionlimit", lambda: 10**9)
    for text in ("[" * 600 + "]" * 600, '[{"a": ' + "[" * 600 + "]" * 600 + "}]"):
        with pytest.raises(InputError, match="nested too deeply"):
            load_claims(w(tmp_path, "d.json", text))
    with pytest.raises(InputError, match="line 1: JSON is nested too deeply"):
        load_claims(w(tmp_path, "d.jsonl", '{"a": ' + "[" * 600 + "]" * 600 + "}\n"))
    ok = ('[{"claim_id": "c1", "concept": "potassium", "value": 5, "unit": "mmol/L", "x": '
          + "[" * 50 + "]" * 50 + ', "s": "[[[[{{{{"}]')
    assert load_claims(w(tmp_path, "ok.json", ok))[0]["claim_id"] == "c1"
    assert loaders.MAX_JSON_DEPTH == 512
