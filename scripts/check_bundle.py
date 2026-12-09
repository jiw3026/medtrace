"""Fail unless playground/medtrace_bundle.json was built from exactly this wheel (same sha256, same files).

python scripts/check_bundle.py dist/medtrace-X.Y.Z-py3-none-any.whl
Run in CI on every OS and in the release workflow: the Playground must run the wheel that is published.
"""
import hashlib
import json
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main(argv):
    if len(argv) != 1:
        print(__doc__)
        return 2
    whl = Path(argv[0])
    bundle = json.loads((ROOT / "playground" / "medtrace_bundle.json").read_text(encoding="utf-8"))
    digest = hashlib.sha256(whl.read_bytes()).hexdigest()
    with zipfile.ZipFile(whl) as z:
        files = {n: z.read(n).decode("utf-8") for n in z.namelist() if not n.endswith("/")}
    problems = []
    if bundle["wheel"] != whl.name:
        problems.append(f"bundle is for {bundle['wheel']}, wheel is {whl.name}")
    if bundle["sha256"] != digest:
        problems.append(f"bundle sha256 {bundle['sha256']} != built wheel {digest}")
    if bundle["files"] != files:
        diff = sorted(set(bundle["files"]) ^ set(files)) or sorted(k for k in files if bundle["files"].get(k) != files[k])
        problems.append(f"file contents differ: {diff[:5]}")
    if problems:
        print("\n".join("BUNDLE MISMATCH: " + p for p in problems))
        print(f"Rebuild with: python playground/build_bundle.py {whl}  (using requirements/build-constraints.txt)")
        return 1
    print(f"playground bundle == {whl.name} (sha256 {digest})")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
