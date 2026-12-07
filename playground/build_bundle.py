"""Pack a built medtrace wheel into medtrace_bundle.json for the browser Playground.

The bundle contains every file of the wheel unchanged (text) plus the wheel's sha256, so the page runs exactly the
released package. Usage: python playground/build_bundle.py dist/medtrace-<version>-py3-none-any.whl
"""
import hashlib
import json
import sys
import zipfile
from pathlib import Path

whl = Path(sys.argv[1])
data = whl.read_bytes()
files = {}
with zipfile.ZipFile(whl) as z:
    for name in z.namelist():
        if name.endswith("/"):
            continue
        files[name] = z.read(name).decode("utf-8")
out = Path(__file__).resolve().parent / "medtrace_bundle.json"
out.write_text(json.dumps({"wheel": whl.name, "sha256": hashlib.sha256(data).hexdigest(), "files": files}),
               encoding="utf-8")
print(f"wrote {out} ({len(files)} files, wheel sha256 {hashlib.sha256(data).hexdigest()[:16]}...)")
