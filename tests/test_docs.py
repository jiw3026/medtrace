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
