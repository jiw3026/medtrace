"""Install a built wheel (or a PyPI/TestPyPI spec) into a fresh venv and smoke-test it OUTSIDE the source tree.

Usage:
    python scripts/verify_install.py dist/medtrace-0.1.0-py3-none-any.whl
    python scripts/verify_install.py "medtrace==0.1.0" --index-url https://test.pypi.org/simple/
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
import venv
from pathlib import Path

CHECK = r'''
import json, sys, pathlib, importlib.metadata as md
import medtrace
from medtrace import Auditor, load_example, Status
p = pathlib.Path(medtrace.__file__).resolve()
assert "site-packages" in str(p) or "dist-packages" in str(p), p
assert (p.parent / "data" / "example_claims.json").exists()
assert (p.parent / "py.typed").exists()
r = Auditor().verify(**load_example())
c = r.counts()
assert c == {"SUPPORTED": 4, "CONTRADICTED": 6, "INSUFFICIENT_EVIDENCE": 1, "CONFLICTING_EVIDENCE": 1,
             "NOT_VERIFIABLE": 2}, c
r.to_json("api_report.json"); r.to_html("api_report.html")
reqs = md.requires("medtrace") or []
base = [q for q in reqs if "extra ==" not in q]
assert base == [], base
print(json.dumps({"version": medtrace.__version__, "location": str(p.parent), "counts": c}))
'''


def run(cmd, cwd, **kw):
    print("+", " ".join(str(c) for c in cmd), flush=True)
    try:
        return subprocess.run([str(c) for c in cmd], cwd=cwd, check=True, text=True, capture_output=True, **kw)
    except subprocess.CalledProcessError as exc:
        print(f"FAILED (exit {exc.returncode}): {' '.join(str(c) for c in cmd)}", file=sys.stderr)
        print("--- stdout ---\n" + (exc.stdout or ""), file=sys.stderr)
        print("--- stderr ---\n" + (exc.stderr or ""), file=sys.stderr)
        raise


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("target", help="wheel/sdist path or requirement spec")
    ap.add_argument("--index-url")
    ap.add_argument("--extra-index-url")
    a = ap.parse_args()
    target = a.target
    if Path(target).exists():
        target = str(Path(target).resolve())
    with tempfile.TemporaryDirectory(prefix="medtrace-install-") as tmp:
        tmp = Path(tmp)
        env_dir = tmp / "venv"
        venv.EnvBuilder(with_pip=True, clear=True).create(env_dir)
        py = env_dir / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        exe = env_dir / ("Scripts/medtrace.exe" if os.name == "nt" else "bin/medtrace")
        cmd = [py, "-m", "pip", "install", "--disable-pip-version-check", target]
        if a.index_url:
            cmd += ["--index-url", a.index_url]
        if a.extra_index_url:
            cmd += ["--extra-index-url", a.extra_index_url]
        if Path(a.target).suffix == ".whl":
            cmd.append("--no-index")  # zero runtime dependencies: must install fully offline
        run(cmd, tmp)
        work = tmp / "work"
        work.mkdir()
        out = run([py, "-I", "-c", CHECK], work)
        print(out.stdout.strip())
        freeze = [d["name"] for d in json.loads(run([py, "-m", "pip", "list", "--format=json"], work).stdout)]
        extra = [x for x in freeze if x.lower() not in ("medtrace", "pip", "setuptools")]
        assert not extra, f"unexpected packages installed: {extra}"
        print("installed packages:", freeze)
        print(run([exe, "--version"], work).stdout.strip())
        run([exe, "example", "--out", "demo", "--run"], work)
        for f in ("report.json", "report.html", "report.csv"):
            assert (work / "demo" / f).stat().st_size > 0, f
        data = json.loads((work / "demo" / "report.json").read_text(encoding="utf-8"))
        assert data["counts"]["SUPPORTED"] == 4
        res = subprocess.run([str(exe), "verify", "demo/example_claims.json", "demo/example_evidence.csv",
                              "--patient-id", "P001", "--encounter-id", "E1", "--as-of", "2026-01-01T12:00:00Z",
                              "-q", "--fail-on", "CONTRADICTED"], cwd=work)
        assert res.returncode == 1, res.returncode
        res = subprocess.run([str(exe), "verify", "missing.json", "demo/example_evidence.csv"], cwd=work,
                             capture_output=True, text=True)
        assert res.returncode == 2 and "error" in res.stderr
        print(run([py, "-m", "medtrace", "parse", "Potassium is 5.8 mmol/L"], work).stdout.strip())
    print("INSTALL VERIFICATION PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
