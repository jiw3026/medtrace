"""Basic privacy and security checks."""
import logging
import socket

import pytest

from medtrace import Auditor, load_example
from medtrace.cli import main


@pytest.fixture
def no_network(monkeypatch):
    def guard(*a, **k):
        raise AssertionError("network access attempted")
    monkeypatch.setattr(socket, "socket", guard)
    monkeypatch.setattr(socket, "create_connection", guard)
    monkeypatch.setattr(socket, "getaddrinfo", guard)


def test_no_network_during_verification_and_reports(no_network, tmp_path):
    rep = Auditor().verify(**load_example())
    rep.to_html(tmp_path / "r.html")
    rep.to_json(tmp_path / "r.json")
    rep.to_csv(tmp_path / "r.csv")
    assert main(["example", "--out", str(tmp_path / "x"), "--run"]) == 0


def test_logs_do_not_contain_patient_values(caplog):
    caplog.set_level(logging.DEBUG, logger="medtrace")
    ex = load_example()
    Auditor().verify(**ex)
    text = caplog.text
    assert caplog.records  # something was logged ...
    for secret in ("P001", "5.8", "potassium", "E1"):
        assert secret not in text  # ... but no identifiers, concepts or values


def test_library_does_not_configure_root_logging():
    assert not any(isinstance(h, logging.StreamHandler) and h.stream is not None
                   for h in logging.getLogger("medtrace").handlers if not isinstance(h, logging.NullHandler))


def test_data_issues_contain_no_values():
    ev = [{"record_id": "r1", "patient_id": "P1", "concept": "potassium", "value": "SECRET-123", "unit": "mmol/L",
           "measured_at": "2026-01-01T08:00:00Z"}]
    rep = Auditor().verify([], ev, patient_id="P1")
    assert "SECRET-123" not in str(rep.data_issues)


def test_no_telemetry_or_network_modules_imported():
    # compare against a baseline interpreter so that site customisations (sitecustomize, .pth files) that
    # already import network modules do not cause a false failure
    import subprocess
    import sys
    mods = "('urllib.request', 'http.client', 'requests', 'ssl', 'socket')"
    base = subprocess.run([sys.executable, "-c", f"import sys; print(sorted(m for m in {mods} if m in sys.modules))"],
                          capture_output=True, text=True, check=True).stdout.strip()
    after = subprocess.run([sys.executable, "-c", "import sys, medtrace, medtrace.cli; "
                            f"print(sorted(m for m in {mods} if m in sys.modules))"],
                           capture_output=True, text=True, check=True).stdout.strip()
    assert after == base


def test_source_has_no_network_imports():
    import re
    from pathlib import Path

    import medtrace
    pkg = Path(medtrace.__file__).parent
    pattern = re.compile(r"^\s*(import|from)\s+(socket|urllib|http|requests|ssl|ftplib|smtplib)\b", re.M)
    offenders = [p.name for p in pkg.rglob("*.py") if pattern.search(p.read_text(encoding="utf-8"))]
    assert offenders == []
