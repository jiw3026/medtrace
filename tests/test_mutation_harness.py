"""The mutation harness must not count environment/collection failures as detected bugs."""
import importlib.util
import shutil
import tempfile
import types
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "mutation_check.py"
pytestmark = pytest.mark.skipif(not SCRIPT.exists(), reason="scripts not available")


def _load():
    spec = importlib.util.spec_from_file_location("mutation_check", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_classify_exit_codes():
    m = _load()
    P = lambda code: types.SimpleNamespace(returncode=code)  # noqa: E731
    assert m.classify(P(0), {"tests": 5, "failures": 0, "errors": 0}) == "SURVIVED"
    assert m.classify(P(1), {"tests": 5, "failures": 1, "errors": 0}) == "KILLED"
    assert m.classify(P(1), {"tests": 5, "failures": 0, "errors": 1}) == "INVALID"   # setup error only
    assert m.classify(P(2), {"tests": 0, "failures": 0, "errors": 1}) == "INVALID"   # collection error
    assert m.classify(P(4), None) == "INVALID"                                        # usage error
    assert m.classify(P(5), {"tests": 0, "failures": 0, "errors": 0}) == "INVALID"   # no tests


def test_broken_source_is_invalid_not_killed():
    m = _load()
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "src"
        shutil.copytree(ROOT / "src", src)
        (src / "medtrace" / "engine.py").write_text("this is not python(\n", encoding="utf-8")
        junit = Path(tmp) / "r.xml"
        proc = m._run_pytest(src, tmp, junit)
        assert m.classify(proc, m._junit_counts(junit)) == "INVALID", proc.stdout[-500:]


def test_import_path_points_to_copy():
    m = _load()
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "src"
        shutil.copytree(ROOT / "src", src)
        assert m._imported_path(src, tmp).startswith(str(Path(tmp).resolve()))


def test_skipped_and_invalid_fail_the_run(monkeypatch, capsys):
    m = _load()
    monkeypatch.setattr(m, "MUTATIONS", [("x", "anchor missing", "engine.py", "NO SUCH TEXT", "y")])
    assert m.main(run_baseline=False) == 1
    out = capsys.readouterr().out
    assert "0/1 KILLED" in out and "1 SKIPPED" in out
