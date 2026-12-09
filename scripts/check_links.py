"""Check links in the docs, README, notebooks, Playground and dataset card.

Offline (default): relative links and every github.com/jiw3026/medtrace/(blob|tree)/main/<path> or Colab
github/jiw3026/medtrace/blob/main/<path> link must point to a file that exists in this checkout, and in-page
anchors must exist. --online additionally requests every external URL (run after the repository, PyPI project,
Space and dataset are public).
"""
import argparse
import re
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = "jiw3026/medtrace"
SKIP_DIRS = {".git", "node_modules", ".venv", "dist", "build", ".pytest_cache"}
URL = re.compile(r"https?://[^\s)\"'<>`\]]+")
MD_LINK = re.compile(r"\[[^\]]*\]\(([^)\s]+)\)")
LOCAL = [re.compile(rf"https://github\.com/{REPO}/(?:blob|tree)/main/([^#?]*)"),
         re.compile(rf"https://colab\.research\.google\.com/github/{REPO}/blob/main/([^#?]*)"),
         re.compile(rf"https://raw\.githubusercontent\.com/{REPO}/main/([^#?]*)")]


def files():
    for p in ROOT.rglob("*"):
        if p.is_file() and not (set(p.relative_to(ROOT).parts) & SKIP_DIRS) and p.suffix in {".md", ".html", ".ipynb", ".yml", ".yaml", ".toml"}:
            yield p


def anchors(md):
    out = set()
    for line in md.read_text(encoding="utf-8").splitlines():
        if line.startswith("#"):
            t = line.lstrip("#").strip().lower()
            out.add(re.sub(r"[^\w\- ]", "", t).replace(" ", "-"))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--online", action="store_true")
    a = ap.parse_args(argv)
    problems, external = [], set()
    for f in files():
        text = f.read_text(encoding="utf-8", errors="replace")
        rel = f.relative_to(ROOT)
        for url in URL.findall(text):
            url = url.rstrip(".,;:")
            for rx in LOCAL:
                m = rx.match(url)
                if m:
                    target = m.group(1).rstrip("/")
                    if target and not (ROOT / target).exists():
                        problems.append(f"{rel}: {url} -> {target} does not exist in this checkout")
                    break
            else:
                if "{" not in url and "localhost" not in url and "127.0.0.1" not in url:
                    external.add(url)
        if f.suffix == ".md":
            for link in MD_LINK.findall(text):
                if link.startswith(("http://", "https://", "mailto:")):
                    continue
                path, _, frag = link.partition("#")
                target = (f.parent / path).resolve() if path else f
                if not target.exists():
                    problems.append(f"{rel}: relative link {link} -> missing file")
                elif frag and target.suffix == ".md" and frag not in anchors(target):
                    problems.append(f"{rel}: anchor #{frag} not found in {target.relative_to(ROOT)}")
    if a.online:
        for url in sorted(external):
            try:
                req = urllib.request.Request(url, method="GET", headers={"User-Agent": "medtrace-link-check"})
                with urllib.request.urlopen(req, timeout=20) as r:
                    code = r.status
            except Exception as exc:
                code = getattr(exc, "code", None) or type(exc).__name__
            if not (isinstance(code, int) and code < 400):
                problems.append(f"external: {url} -> {code}")
    print(f"checked {len(external)} external URL(s){' online' if a.online else ' (not requested; use --online)'}")
    for p in problems:
        print("BROKEN", p)
    print("links OK" if not problems else f"{len(problems)} problem(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
