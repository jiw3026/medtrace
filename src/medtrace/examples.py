"""Bundled synthetic example data (no real patient data)."""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any, Dict, List, Tuple, Union

from .loaders import load_claims, load_evidence

__all__ = ["example_paths", "load_example", "write_example"]

EXAMPLE_PATIENT_ID = "P001"
EXAMPLE_ENCOUNTER_ID = "E1"
EXAMPLE_AS_OF = "2026-01-01T12:00:00Z"


def _data_dir() -> Path:
    try:
        from importlib.resources import files
        return Path(str(files("medtrace") / "data"))
    except Exception:  # pragma: no cover
        return Path(__file__).resolve().parent / "data"


def example_paths() -> Tuple[Path, Path]:
    """Return ``(claims_path, evidence_path)`` of the bundled example."""
    d = _data_dir()
    return d / "example_claims.json", d / "example_evidence.csv"


def load_example() -> Dict[str, Any]:
    """Return keyword arguments for :meth:`Auditor.verify` using synthetic data."""
    c, e = example_paths()
    return {
        "claims": load_claims(c),
        "evidence": load_evidence(e),
        "patient_id": EXAMPLE_PATIENT_ID,
        "encounter_id": EXAMPLE_ENCOUNTER_ID,
        "as_of": EXAMPLE_AS_OF,
    }


def write_example(out_dir: Union[str, Path]) -> List[Path]:
    """Copy the example files into ``out_dir`` and return their paths."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    written = []
    for src in example_paths():
        dst = out / src.name
        shutil.copyfile(src, dst)
        written.append(dst)
    return written
