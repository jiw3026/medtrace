"""Report generation: JSON strictness, HTML escaping, CSV injection."""
import csv
import io
import json

from conftest import S, rec, run, val

from medtrace import DISCLAIMER

T = "2026-01-01T08:00:00Z"
XSS = '<script>alert("x")</script>'


def _report():
    e = [rec("a", "potassium", 5.8, "mmol/L", T, source=XSS, note=XSS),
         rec("b", XSS, 1, "mg/L", T)]
    claims = [val("potassium", 5.8, "mmol/L", cid=XSS, text=XSS), val(XSS, 1, "mg/L", cid="c2"),
              {"claim_id": "=HYPERLINK(\"http://evil\")", "concept": "potassium", "value": "inf", "unit": "mmol/L"}]
    return run(claims, e, patient_id="P1")


def test_html_is_escaped(tmp_path):
    rep = _report()
    html = rep.to_html(tmp_path / "r.html")
    assert "<script>" not in html and "&lt;script&gt;" in html
    assert (tmp_path / "r.html").read_text(encoding="utf-8") == html
    assert "Content-Security-Policy" in html
    for external in ("<link", "src=", 'href="http', "<script", "url("):
        assert external not in html  # self-contained, no external resources or scripts
    assert DISCLAIMER.split(".")[0] in html


def test_json_is_strict_and_complete(tmp_path):
    rep = _report()
    text = rep.to_json(tmp_path / "out" / "r.json")
    data = json.loads(text)  # parses
    json.dumps(data, allow_nan=False)
    assert set(data) == {"metadata", "disclaimer", "counts", "results", "data_issues"}
    r0 = data["results"][0]
    for key in ("status", "rule", "reason", "rules_applied", "checks", "evidence_used", "excluded", "flags"):
        assert key in r0
    assert r0["evidence_used"][0]["source"] == XSS  # data preserved verbatim in JSON
    assert data["counts"]["SUPPORTED"] == 2


def test_csv_formula_injection_neutralised(tmp_path):
    rep = _report()
    text = rep.to_csv(tmp_path / "r.csv")
    rows = list(csv.reader(io.StringIO(text)))
    assert rows[0][0] == "claim_id"
    ids = [r[0] for r in rows[1:]]
    assert ids[2].startswith("'=")


def test_summary_and_accessors(capsys):
    rep = _report()
    text = rep.summary()
    assert "SUPPORTED" in text and capsys.readouterr().out.strip() != ""
    assert rep.summary(print_output=False) == text
    assert rep[0] is rep[rep[0].claim_id]
    assert len(rep.by_status("NOT_VERIFIABLE")) == 1
    assert not rep.all_supported
    assert "SUPPORTED" in repr(rep)
    assert rep[0].status == S.SUPPORTED
