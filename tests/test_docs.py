"""Documentation examples must actually run."""
import re
import runpy
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
pytestmark = pytest.mark.skipif(not (ROOT / "README.md").exists(), reason="docs not available")


def _blocks(path):
    return re.findall(r"```python\n(.*?)```", path.read_text(encoding="utf-8"), re.S)


@pytest.mark.parametrize("i", range(len(_blocks(ROOT / "README.md"))) if (ROOT / "README.md").exists() else [])
def test_readme_python_blocks_run(i, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    code = _blocks(ROOT / "README.md")[i]
    exec(compile(code, f"README-block-{i}", "exec"), {})


@pytest.mark.parametrize("script", sorted((ROOT / "examples").glob("*.py")) if (ROOT / "examples").exists() else [],
                         ids=lambda p: p.name)
def test_example_scripts_run(script, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    runpy.run_path(str(script), run_name="__main__")


def test_validation_cases_all_match():
    import subprocess
    import sys
    script = ROOT / "scripts" / "validation_cases.py"
    if not script.exists():
        pytest.skip("scripts not available")
    out = subprocess.run([sys.executable, str(script)], capture_output=True, text=True)
    assert out.returncode == 0, out.stdout[-2000:]


def test_unit_constants_agree_with_independent_reference():
    import subprocess
    import sys
    script = ROOT / "scripts" / "check_unit_constants.py"
    if not script.exists():
        pytest.skip("scripts not available")
    out = subprocess.run([sys.executable, str(script)], capture_output=True, text=True)
    assert out.returncode == 0, out.stdout[-3000:]


def test_version_is_consistent_everywhere():
    import json as _json
    from pathlib import Path as _P

    import medtrace as _m

    root = _P(__file__).resolve().parents[1]
    v = _m.__version__
    if not (root / "playground" / "medtrace_bundle.json").exists():
        pytest.skip("needs the git checkout (playground/)")
    bundle = _json.loads((root / "playground" / "medtrace_bundle.json").read_text(encoding="utf-8"))
    assert bundle["wheel"] == f"medtrace-{v}-py3-none-any.whl"
    assert "medtrace/_version.py" in bundle["files"] and f'"{v}"' in bundle["files"]["medtrace/_version.py"]
    changelog = (root / "CHANGELOG.md").read_text(encoding="utf-8")
    assert f"## [{v}]" in changelog
    assert (root / "docs" / f"release-notes-{v}.md").exists()


def test_links_resolve_offline():
    import subprocess as _sp
    import sys as _sys
    from pathlib import Path as _P

    root = _P(__file__).resolve().parents[1]
    if not (root / ".git").exists():
        pytest.skip("needs the git checkout")
    r = _sp.run([_sys.executable, str(root / "scripts" / "check_links.py")], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout


def test_korean_readme_example_gives_the_stated_results(tmp_path, monkeypatch):
    path = ROOT / "README.ko.md"
    if not path.exists():
        pytest.skip("needs the git checkout")
    monkeypatch.chdir(tmp_path)
    ns = {}
    exec(compile(_blocks(path)[0], "README.ko-block-0", "exec"), ns)
    assert [(r.claim_id, r.status.value) for r in ns["report"]] == [("c1", "SUPPORTED"), ("c2", "CONTRADICTED")]
    assert (tmp_path / "audit.html").exists()
