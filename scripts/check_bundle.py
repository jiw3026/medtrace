"""Check that a Playground bundle holds exactly the files of a built wheel.

python scripts/check_bundle.py dist/medtrace-X.Y.Z-py3-none-any.whl [--bundle path] [--require-same-sha]

File names and contents must be identical (otherwise exit 1). The wheel's sha256 is compared too, but by default a
different sha256 is only reported: the files inside a wheel are reproducible with the pinned toolchain, while the
zip's compressed bytes depend on the zlib build of the Python that ran the build (e.g. zlib-ng vs zlib), so a wheel
built on a developer machine and one built in CI can differ in sha256 with identical contents. The release workflow
builds the published bundle from the release wheel itself and checks it with --require-same-sha.
"""
import argparse
import hashlib
import json
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("wheel", type=Path)
    ap.add_argument("--bundle", type=Path, default=ROOT / "playground" / "medtrace_bundle.json")
    ap.add_argument("--require-same-sha", action="store_true")
    a = ap.parse_args(argv)
    bundle = json.loads(a.bundle.read_text(encoding="utf-8"))
    digest = hashlib.sha256(a.wheel.read_bytes()).hexdigest()
    with zipfile.ZipFile(a.wheel) as z:
        files = {n: z.read(n).decode("utf-8") for n in z.namelist() if not n.endswith("/")}
    problems = []
    if bundle["wheel"] != a.wheel.name:
        problems.append(f"bundle is for {bundle['wheel']}, wheel is {a.wheel.name}")
    if bundle["files"] != files:
        diff = sorted(set(bundle["files"]) ^ set(files)) or sorted(k for k in files if bundle["files"].get(k) != files[k])
        problems.append(f"file contents differ: {diff[:5]}")
    same_sha = bundle["sha256"] == digest
    if a.require_same_sha and not same_sha:
        problems.append(f"bundle sha256 {bundle['sha256']} != wheel {digest}")
    if problems:
        print("\n".join("BUNDLE MISMATCH: " + p for p in problems))
        print(f"Rebuild with: python playground/build_bundle.py {a.wheel}")
        return 1
    print(f"bundle files == {a.wheel.name} ({len(files)} files)")
    if same_sha:
        print(f"same wheel sha256 {digest}")
    else:
        print(f"NOTE: identical contents, different zip bytes: bundle {bundle['sha256'][:16]}..., this build "
              f"{digest[:16]}... (zlib differs between build machines; see docstring)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
