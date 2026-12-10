"""Pre-release checks on built artifacts and the repository.

  1. wheel and sdist contain exactly the committed package files (byte-identical to `git HEAD`), nothing else
     from src/, and the expected metadata (name, version, URLs without placeholders, no runtime dependencies);
  2. writes dist/SHA256SUMS;
  3. scans the working tree AND the full git history for secrets and for restricted-dataset files.

Usage: python scripts/release_check.py [dist_dir]     (exit 1 on any failure)
"""
from __future__ import annotations

import hashlib
import re
import subprocess
import sys
import tarfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SECRET_PATTERNS = {
    "private key": r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----",
    "AWS access key": r"AKIA[0-9A-Z]{16}",
    "GitHub token": r"gh[pousr]_[A-Za-z0-9]{36,}",
    "PyPI token": r"pypi-AgE[A-Za-z0-9_-]{50,}",
    "Hugging Face token": r"hf_[A-Za-z0-9]{30,}",
    "LLM provider API key": r"sk-(?:ant-)?[A-Za-z0-9_-]{32,}",
    "Slack token": r"xox[baprs]-[A-Za-z0-9-]{10,}",
    "generic secret assignment": r"(?i)(?:password|passwd|secret|api_key|apikey|token)\s*[:=]\s*['\"][^'\"\s]{12,}['\"]",
}
RESTRICTED_NAMES = re.compile(r"(?i)(labevents|chartevents|d_labitems|admissions|patients|noteevents|lab\.csv)"
                              r"\.csv(\.gz)?$|mimic.*\.(csv|parquet)(\.gz)?$|eicu.*\.(csv|parquet)(\.gz)?$")


def git(*args) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=True).stdout


def main() -> int:
    dist = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "dist"
    fails: list[str] = []
    committed = {p: subprocess.run(["git", "show", f"HEAD:{p}"], cwd=ROOT, capture_output=True, check=True).stdout
                 for p in git("ls-files", "src/medtrace").split() if not p.endswith("/")}
    if git("status", "--porcelain", "src"):
        fails.append("src/ has uncommitted changes: build from a clean commit")
    whl = sorted(dist.glob("*.whl"))
    sdist = sorted(dist.glob("*.tar.gz"))
    if len(whl) != 1 or len(sdist) != 1:
        fails.append(f"expected exactly one wheel and one sdist in {dist}, found {len(whl)} / {len(sdist)}")
    else:
        with zipfile.ZipFile(whl[0]) as z:
            pkg = {n: z.read(n) for n in z.namelist() if n.startswith("medtrace/")}
            meta = next(z.read(n).decode() for n in z.namelist() if n.endswith(".dist-info/METADATA"))
        expect = {p[len("src/"):]: b for p, b in committed.items()}
        if set(pkg) != set(expect):
            fails.append(f"wheel files differ from git: extra={sorted(set(pkg) - set(expect))} "
                         f"missing={sorted(set(expect) - set(pkg))}")
        diff = [n for n in expect if n in pkg and pkg[n] != expect[n]]
        if diff:
            fails.append(f"wheel files not byte-identical to git HEAD: {diff}")
        if "OWNER/" in meta:
            fails.append("placeholder OWNER in wheel metadata")
        if re.search(r"^Requires-Dist: (?!.*extra ==)", meta, re.M):
            fails.append("wheel declares runtime dependencies")
        version = re.search(r"^Version: (.+)$", meta, re.M).group(1).strip()
        if f'__version__ = "{version}"' not in committed["src/medtrace/_version.py"].decode():
            fails.append("wheel version != src/medtrace/_version.py")
        with tarfile.open(sdist[0]) as t:
            names = t.getnames()
            top = names[0].split("/")[0]
            for p, b in committed.items():
                m = t.extractfile(f"{top}/{p}") if f"{top}/{p}" in names else None
                if m is None or m.read() != b:
                    fails.append(f"sdist file missing or different: {p}")
        sums = "".join(f"{hashlib.sha256(f.read_bytes()).hexdigest()}  {f.name}\n" for f in whl + sdist)
        (dist / "SHA256SUMS").write_text(sums, encoding="utf-8")
        print(sums, end="")
    # secrets: working tree + full history
    tree_hits, hist_hits = [], []
    for f in git("ls-files").split():
        p = ROOT / f
        if p.is_file() and p.stat().st_size < 5_000_000:
            text = p.read_text(encoding="utf-8", errors="ignore")
            tree_hits += [f"{f}: {name}" for name, pat in SECRET_PATTERNS.items() if re.search(pat, text)]
        if RESTRICTED_NAMES.search(f):
            fails.append(f"possible restricted dataset file committed: {f}")
    history = git("log", "-p", "--all", "--no-color")
    hist_hits = [name for name, pat in SECRET_PATTERNS.items() if re.search(pat, history)]
    for f in git("log", "--all", "--name-only", "--pretty=format:").split():
        if RESTRICTED_NAMES.search(f):
            fails.append(f"possible restricted dataset file in git history: {f}")
    if tree_hits:
        fails.append(f"secret-like strings in working tree: {tree_hits}")
    if hist_hits:
        fails.append(f"secret-like strings in git history: {hist_hits}")
    print(f"checked {len(committed)} package files, {len(git('ls-files').split())} tracked files, "
          f"{len(git('rev-list', '--all').split())} commit(s) of history")
    for f in sorted(set(fails)):
        print("FAIL", f)
    print("RELEASE CHECK PASSED" if not fails else f"RELEASE CHECK FAILED ({len(set(fails))})")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
