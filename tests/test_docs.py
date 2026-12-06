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
