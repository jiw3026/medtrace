"""Assemble the Hugging Face upload folders from this checkout and a built wheel, with checks.

python scripts/make_launch_kit.py --dist dist --out launch-kit

launch-kit/hf-space/    -> upload to the Space  jiw3026/MedTrace  (SDK: static)
launch-kit/hf-dataset/  -> upload to the dataset jiw3026/MedTrace-Bench
launch-kit/MANIFEST.txt -> sha256 of every file, plus the wheel/sdist checksums the Space must show
"""
import argparse
import hashlib
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--dist", default=str(ROOT / "dist"))
    ap.add_argument("--out", default=str(ROOT / "launch-kit"))
    a = ap.parse_args(argv)
    dist, out = Path(a.dist), Path(a.out)
    sys.path.insert(0, str(ROOT / "src"))
    from medtrace import __version__ as v

    whl = dist / f"medtrace-{v}-py3-none-any.whl"
    sdist = dist / f"medtrace-{v}.tar.gz"
    problems = []
    for f in (whl, sdist):
        if not f.exists():
            problems.append(f"missing {f}")
    bundle = json.loads((ROOT / "playground" / "medtrace_bundle.json").read_text(encoding="utf-8"))
    if whl.exists() and bundle["sha256"] != sha(whl):
        problems.append(f"playground bundle was built from another wheel ({bundle['sha256'][:12]} != {sha(whl)[:12]}); "
                        f"run: python playground/build_bundle.py {whl}")
    if bundle["wheel"] != whl.name:
        problems.append(f"bundle wheel name {bundle['wheel']} != {whl.name}")
    if problems:
        print("\n".join("ERROR " + p for p in problems))
        return 1
    if out.exists():
        shutil.rmtree(out)
    space, ds = out / "hf-space", out / "hf-dataset"
    space.mkdir(parents=True)
    (ds / "results").mkdir(parents=True)
    for name in ("README.md", "index.html", "medtrace_bundle.json"):
        shutil.copy(ROOT / "playground" / name, space / name)
    shutil.copy(ROOT / "benchmark" / "DATASET_CARD.md", ds / "README.md")
    shutil.copy(ROOT / "benchmark" / "data" / "medtrace_bench_v0.1.jsonl", ds / "medtrace_bench_v0.1.jsonl")
    shutil.copy(ROOT / "benchmark" / "data" / "review_sample.md", ds / "review_sample.md")
    for name in ("RESULTS.md", "results.json"):
        shutil.copy(ROOT / "benchmark" / "results" / name, ds / "results" / name)
    lines = [f"medtrace {v}", f"wheel  {sha(whl)}  {whl.name}", f"sdist  {sha(sdist)}  {sdist.name}",
             "The Space page must show the wheel sha256 above.", ""]
    for f in sorted(p for p in out.rglob("*") if p.is_file()):
        lines.append(f"{sha(f)}  {f.relative_to(out).as_posix()}")
    (out / "MANIFEST.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {out} (Space: {len(list(space.iterdir()))} files, dataset: {sum(1 for p in ds.rglob('*') if p.is_file())} files)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
