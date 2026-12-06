"""End-to-end: bundled synthetic example, CLI and batch verification."""
import json
import subprocess
import sys

import pytest

from medtrace import Auditor, Status, load_example
from medtrace.cli import main

EXPECTED = {
    "c1": "SUPPORTED", "c2": "SUPPORTED", "c3": "CONTRADICTED", "c4": "SUPPORTED", "c5": "CONTRADICTED",
    "c6": "CONTRADICTED", "c7": "CONFLICTING_EVIDENCE", "c8": "CONTRADICTED", "c9": "INSUFFICIENT_EVIDENCE",
    "c10": "SUPPORTED", "c11": "NOT_VERIFIABLE", "c12": "CONTRADICTED", "c13": "NOT_VERIFIABLE",
    "c14": "CONTRADICTED",
}
FLAGS = {"c3": "OUTDATED_VALUE_MATCH", "c5": "FUTURE_LEAKAGE_SUSPECTED", "c6": "FUTURE_LEAKAGE_SUSPECTED",
         "c8": "POSSIBLE_ENCOUNTER_MIXUP", "c10": "PARSED_FROM_TEXT", "c12": "PATIENT_ID_MISMATCH",
         "c14": "POSSIBLE_PATIENT_MIXUP"}


def test_bundled_example_python_api(tmp_path):
    rep = Auditor().verify(**load_example())
    assert {r.claim_id: r.status.value for r in rep} == EXPECTED
    for cid, flag in FLAGS.items():
        assert flag in rep[cid].flags, cid
    rep.to_json(tmp_path / "r.json")
    rep.to_html(tmp_path / "r.html")
    data = json.loads((tmp_path / "r.json").read_text(encoding="utf-8"))
    assert data["counts"]["SUPPORTED"] == 4


def test_cli_example_run(tmp_path, capsys):
    assert main(["example", "--out", str(tmp_path), "--run"]) == 0
    out = capsys.readouterr().out
    assert "CONTRADICTED" in out
    for f in ("report.json", "report.html", "report.csv", "example_claims.json", "example_evidence.csv"):
        assert (tmp_path / f).exists()
    data = json.loads((tmp_path / "report.json").read_text(encoding="utf-8"))
    assert {r["claim_id"]: r["status"] for r in data["results"]} == EXPECTED


def test_cli_verify_options_and_exit_codes(tmp_path, capsys):
    main(["example", "--out", str(tmp_path)])
    c, e = str(tmp_path / "example_claims.json"), str(tmp_path / "example_evidence.csv")
    base = ["verify", c, e, "--patient-id", "P001", "--encounter-id", "E1", "--as-of", "2026-01-01T12:00:00Z"]
    assert main(base + ["-q"]) == 0
    assert main(base + ["-q", "--fail-on", "CONTRADICTED"]) == 1
    assert main(base + ["-q", "--fail-on", "SUPPORTED", "--fail-on", "NOT_VERIFIABLE"]) == 1
    assert main(base + ["-q", "--csv", str(tmp_path / "x.csv"), "--precision", "exact",
                        "--future-match", "insufficient"]) == 0
    assert (tmp_path / "x.csv").exists()
    capsys.readouterr()
    assert main(["verify", c, str(tmp_path / "missing.csv")]) == 2
    assert "error" in capsys.readouterr().err
    assert main(base[:5] + ["--as-of", "yesterday"]) == 2
    assert main(base + ["--assume-timezone", "Mars/Olympus"]) == 2
    assert main(base + ["--map", "nonsense"]) == 2


def test_cli_map_and_preset(tmp_path, capsys):
    (tmp_path / "lab.csv").write_text(
        "labevent_id,subject_id,hadm_id,label,valuenum,valueuom,charttime,storetime\n"
        "1,10001,20001,Potassium,5.8,mEq/L,2026-01-01 08:00:00,2026-01-01 08:40:00\n", encoding="utf-8")
    (tmp_path / "c.json").write_text(json.dumps([{"concept": "potassium", "value": 5.8, "unit": "mmol/L"}]),
                                     encoding="utf-8")
    args = ["verify", str(tmp_path / "c.json"), str(tmp_path / "lab.csv"), "--patient-id", "10001",
            "--as-of", "2026-01-01T12:00:00Z", "--assume-timezone", "UTC", "--json", str(tmp_path / "r.json"),
            "--fail-on", "INSUFFICIENT_EVIDENCE", "--fail-on", "NOT_VERIFIABLE", "--fail-on", "CONTRADICTED"]
    assert main(args + ["--preset", "mimic-iv-labevents"]) == 0
    assert main(args + ["--map", "subject_id=patient_id", "--map", "label=concept", "--map", "valuenum=value",
                        "--map", "valueuom=unit", "--map", "charttime=measured_at",
                        "--map", "storetime=available_at"]) == 0
    assert main(args) == 2  # no concept/value columns without a mapping


def test_cli_other_commands(capsys):
    assert main([]) == 0
    assert main(["concepts"]) == 0
    assert "potassium" in capsys.readouterr().out
    assert main(["parse", "Potassium is 5.8 mmol/L. Potassium might be high"]) == 0
    lines = [json.loads(x) for x in capsys.readouterr().out.strip().splitlines()]
    assert [x["parsed"] for x in lines] == [True, False]
    with pytest.raises(SystemExit):
        main(["--version"])


def test_python_dash_m(tmp_path):
    out = subprocess.run([sys.executable, "-m", "medtrace", "--version"], capture_output=True, text=True)
    assert out.returncode == 0 and "medtrace" in out.stdout


def test_batch_verification_shared_index():
    ex = load_example()
    aud = Auditor()
    idx = aud.index(ex["evidence"])
    jobs = [{"claims": [{"concept": "potassium", "value": 5.8, "unit": "mmol/L"}], "patient_id": "P001",
             "as_of": "2026-01-01T12:00:00Z"},
            {"claims": [{"concept": "potassium", "value": 3.2, "unit": "mmol/L"}], "patient_id": "P002",
             "as_of": "2026-01-01T12:00:00Z"}]
    reps = aud.verify_batch(jobs, evidence=idx)
    assert [r[0].status for r in reps] == [Status.SUPPORTED, Status.SUPPORTED]
    with pytest.raises(ValueError):
        aud.verify_batch([{"claims": []}])
    # per-claim patient ids (batch in one report)
    rep = aud.verify([{"concept": "potassium", "value": 5.8, "unit": "mmol/L", "patient_id": "P001"},
                      {"concept": "potassium", "value": 3.2, "unit": "mmol/L", "patient_id": "P002"}],
                     idx, as_of="2026-01-01T12:00:00Z")
    assert [r.status for r in rep] == [Status.SUPPORTED, Status.SUPPORTED]
