"""Pack a built medtrace wheel into medtrace_bundle.json for the browser Playground.

The bundle contains every file of the wheel unchanged (text) plus the wheel's sha256, so the page runs exactly the
packaged code and shows which wheel it came from.

python playground/build_bundle.py dist/medtrace-<version>-py3-none-any.whl [--out path/medtrace_bundle.json]
"""
import argparse
import hashlib
import json
import zipfile
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("wheel", type=Path)
ap.add_argument("--out", type=Path, default=Path(__file__).resolve().parent / "medtrace_bundle.json")
a = ap.parse_args()
data = a.wheel.read_bytes()
files = {}
with zipfile.ZipFile(a.wheel) as z:
    for name in z.namelist():
        if name.endswith("/"):
            continue
        files[name] = z.read(name).decode("utf-8")
a.out.parent.mkdir(parents=True, exist_ok=True)
a.out.write_text(json.dumps({"wheel": a.wheel.name, "sha256": hashlib.sha256(data).hexdigest(), "files": files}),
                 encoding="utf-8")
print(f"wrote {a.out} ({len(files)} files, wheel sha256 {hashlib.sha256(data).hexdigest()[:16]}...)")
