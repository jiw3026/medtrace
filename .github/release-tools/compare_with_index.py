"""Compare local release files with the files a package index (PyPI or TestPyPI) actually serves.

python .github/release-tools/compare_with_index.py --index https://test.pypi.org --version 0.1.0 --dir dist

For every file the index lists for medtrace==VERSION, downloads it and compares its SHA-256 with (a) the digest the
index reports and (b) the local file of the same name. The local directory must hold exactly the wheel and the
sdist that the index serves. Nothing is built or installed, so no build dependencies are needed. Retries while a new
upload is still propagating. Exit 0 only if everything matches.
"""
import argparse
import hashlib
import json
import sys
import time
import urllib.request
from pathlib import Path


def fetch(url, binary=False):
    req = urllib.request.Request(url, headers={"User-Agent": "medtrace-release-check"})
    with urllib.request.urlopen(req, timeout=60) as r:
        data = r.read()
    return data if binary else json.loads(data)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--index", required=True, help="https://pypi.org or https://test.pypi.org")
    ap.add_argument("--version", required=True)
    ap.add_argument("--dir", required=True, type=Path)
    ap.add_argument("--project", default="medtrace")
    ap.add_argument("--attempts", type=int, default=6)
    ap.add_argument("--wait", type=int, default=30)
    a = ap.parse_args(argv)
    local = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
             for p in sorted(a.dir.iterdir()) if p.name.endswith((".whl", ".tar.gz"))}
    url = f"{a.index.rstrip('/')}/pypi/{a.project}/{a.version}/json"
    for attempt in range(1, a.attempts + 1):
        try:
            served = fetch(url)["urls"]
            if {f["filename"] for f in served} >= set(local):
                break
            print(f"attempt {attempt}: index lists {[f['filename'] for f in served]}, waiting for {sorted(local)}")
        except Exception as exc:  # not yet propagated, or transient network error
            print(f"attempt {attempt}: {type(exc).__name__}: {exc}")
        time.sleep(a.wait)
    else:
        print(f"FAIL: {url} never listed {sorted(local)}")
        return 1
    problems = []
    names = {f["filename"] for f in served}
    if names != set(local):
        problems.append(f"file sets differ: index {sorted(names)} vs local {sorted(local)}")
    for f in served:
        got = hashlib.sha256(fetch(f["url"], binary=True)).hexdigest()
        print(f"{f['filename']}\n  local   {local.get(f['filename'], 'MISSING')}\n"
              f"  served  {got}\n  listed  {f['digests']['sha256']}")
        if not (got == f["digests"]["sha256"] == local.get(f["filename"])):
            problems.append(f"{f['filename']}: checksums differ")
    for p in problems:
        print("FAIL:", p)
    if not problems:
        print(f"OK: {a.index} serves exactly the local files for {a.project}=={a.version}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
