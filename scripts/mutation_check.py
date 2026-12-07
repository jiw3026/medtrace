"""Targeted mutation testing: deliberately break safety-critical rules and check the test suite notices.

Each mutation is a realistic bug (e.g. "forgot the as_of filter"). Procedure:
  1. baseline: the unmodified suite must pass against a temporary copy of src/ (otherwise abort, exit 2);
  2. per mutation: apply it (SKIPPED if the anchor is not found exactly once), confirm that `import medtrace`
     resolves to the mutated copy (INVALID otherwise), run the suite with a JUnit report;
  3. KILLED only if pytest exits 1 with at least one test *failure*; collection/import/usage errors are INVALID.
Exit code 0 only if every mutation is KILLED (SKIPPED and INVALID count as failures, never drop out).

Usage:  python scripts/mutation_check.py            (from the repository root; needs pytest + hypothesis)
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
E, U, C, S, P, T, R, L, EV = ("engine.py", "units.py", "concepts.py", "schema.py", "parser.py", "timeutil.py",
                              "report.py", "loaders.py", "evidence.py")

MUTATIONS = [
    ("temporal", "records measured after as_of are used", E,
     "                if r.measured > as_of:\n                    ctx.exclude(\"measured_after_as_of\", r)",
     "                if False:\n                    ctx.exclude(\"measured_after_as_of\", r)"),
    ("temporal", "results not yet available at as_of are used", E,
     "                if r.available > as_of:\n                    ctx.exclude(\"not_yet_available_at_as_of\", r)",
     "                if False:\n                    ctx.exclude(\"not_yet_available_at_as_of\", r)"),
    ("temporal", "claimed window is ignored", E,
     "            if (ws is not None and r.measured < ws) or (end is not None and r.measured > end):",
     "            if False:"),
    ("temporal", "naive timestamps silently accepted as local time", T,
     "        if assume_tz is None:\n            raise TimeParseError(",
     "        if assume_tz is None and False:\n            raise TimeParseError("),
    ("identity", "evidence of all patients is used", E,
     "        records = idx.by_patient_concept.get((patient, concept.id), [])",
     "        records = idx.by_concept.get(concept.id, [])"),
    ("identity", "encounter restriction ignored", E,
     "            if encounter is not None and r.encounter != encounter:",
     "            if False:"),
    ("identity", "claim naming another patient is accepted", E,
     "        if pid is not None and cp is not None and cp != pid:",
     "        if False:"),
    ("numeric", "loose tolerance (+10%)", E,
     "        return abs(claim_v - r) <= tol + eps",
     "        return abs(claim_v - r) <= tol + eps + 0.1 * abs(r)"),
    ("numeric", "record rounding added even without conversion", E,
     "            tol = claim_h + (0.0 if c.same_unit else c.half)",
     "            tol = claim_h + c.half"),
    ("numeric", "'>' treated as '>='", E,
     "            return r - claim_v > eps",
     "            return r - claim_v >= -eps"),
    ("numeric", "scientific-notation precision not capped", S,
     "    exp = min(exp, 0)",
     "    exp = exp"),
    ("selection", "oldest record used instead of latest", E,
     "                t, g = groups[-1]\n                ctx.decided_time = t",
     "                t, g = groups[0]\n                ctx.decided_time = t"),
    ("selection", "unusable newer records silently skipped", E,
     "        if not ctx.shadows or rule not in self._DECIDING_RULES:",
     "        if True:"),
    ("conflict", "same-time disagreement never detected", E,
     "                if abs(a.value - b.value) > tol:\n                    return False",
     "                if False:\n                    return False"),
    ("conflict", "records split on the claim count as support", E,
     "            return \"conflict\"\n\n        def note_conflicts",
     "            return \"match\"\n\n        def note_conflicts"),
    ("availability", "absence of evidence reported as CONTRADICTED", E,
     "        return (Status.INSUFFICIENT_EVIDENCE, \"evidence.availability\",",
     "        return (Status.CONTRADICTED, \"evidence.availability\","),
    ("availability", "look-ahead match not detected", E,
     "        if fut and self.future_match_policy == \"contradict\":",
     "        if False:"),
    ("trend", "within-precision change treated as a direction", E,
     "        if abs(delta) <= band + eps:\n            return (\"increasing\" if delta > 0 else \"decreasing\"), delta, band, True",
     "        if False:\n            return (\"increasing\" if delta > 0 else \"decreasing\"), delta, band, True"),
    ("trend", "'stable' range check removed", E,
     "            if spread > threshold + 1e-9 * max(1.0, max(abs(v) for v in vals)):",
     "            if False:"),
    ("trend", "fewer than two points accepted", E,
     "        if len(groups) < 2:\n            fut_groups",
     "        if len(groups) < 1:\n            fut_groups"),
    ("units", "wrong glucose molar mass (170 instead of 180.156)", C,
     "molar_mass=180.156", "molar_mass=170.0"),
    ("units", "calcium valence 1 instead of 2", C,
     "\"mg/dL\", (\"ca\", \"total calcium\", \"serum calcium\"), molar_mass=40.078, valence=2)",
     "\"mg/dL\", (\"ca\", \"total calcium\", \"serum calcium\"), molar_mass=40.078, valence=1)"),
    ("units", "claim unit not checked against the concept", E,
     "        if concept.dimensions and ud.dimension not in concept.dimensions:",
     "        if False:"),
    ("concept", "differing codes compared anyway", E,
     "                    ctx.exclude(\"code_mismatch\", r)\n                    continue",
     "                    pass"),
    ("concept", "'NA' resolves to a concept", C,
     "_MISSING_MARKERS = frozenset({\"na\", ", "_MISSING_MARKERS = frozenset({"),
    ("parser", "negated sentences are parsed", P,
     "    if _NEGATION.search(s):", "    if False:"),
    ("loader", "near-miss column names accepted", L,
     "    bad = near_miss_fields(keys, allowed)\n    if bad:", "    bad = near_miss_fields(keys, allowed)\n    if False:"),
    ("security", "HTML not escaped", R,
     "    return html.escape(\"\" if v is None else str(v), quote=True)", "    return \"\" if v is None else str(v)"),
    ("security", "CSV formula injection not neutralised", R,
     "    if s and s[0] in (\"=\", \"+\", \"-\", \"@\", \"\\t\", \"\\r\"):", "    if False:"),
    ("data", "exact duplicates not de-duplicated", EV,
     "                    rec.duplicate_of = rec.record_id\n", "                    pass\n"),
]


STATUS_HELP = {
    "KILLED": "at least one test failed on an assertion while the mutated source was imported",
    "SURVIVED": "all tests passed against the mutated source: the tests would NOT catch this bug",
    "INVALID": "tests could not run properly (collection/import/usage error) - says nothing about the tests",
    "SKIPPED": "the mutation could not be applied (anchor text not found exactly once)",
}


def _run_pytest(src: Path, tmp: str, junit: Path):
    env = dict(os.environ, PYTHONPATH=str(src), PYTHONDONTWRITEBYTECODE="1",
               MEDTRACE_EXPECT_SRC=str(src / "medtrace"))
    return subprocess.run([sys.executable, "-m", "pytest", "-x", "-q", "-p", "no:cacheprovider",
                           "-m", "not perf", f"--junitxml={junit}", str(ROOT / "tests")],
                          cwd=tmp, env=env, capture_output=True, text=True)


def _junit_counts(junit: Path):
    import xml.etree.ElementTree as ET
    if not junit.exists():
        return None
    root = ET.parse(junit).getroot()
    suites = [root] if root.tag == "testsuite" else list(root)
    tot = {"tests": 0, "failures": 0, "errors": 0}
    for s in suites:
        for k in tot:
            tot[k] += int(s.get(k, 0))
    return tot


def _imported_path(src: Path, tmp: str) -> str:
    env = dict(os.environ, PYTHONPATH=str(src), PYTHONDONTWRITEBYTECODE="1")
    out = subprocess.run([sys.executable, "-c", "import medtrace, os; print(os.path.realpath(medtrace.__file__))"],
                         cwd=tmp, env=env, capture_output=True, text=True)
    return out.stdout.strip()


def classify(proc, counts) -> str:
    # pytest exit codes: 0 all passed, 1 some tests failed, 2 interrupted (e.g. collection errors),
    # 3 internal error, 4 usage error, 5 no tests collected
    if proc.returncode == 0:
        return "SURVIVED"
    if proc.returncode == 1 and counts is not None and counts["failures"] > 0:
        return "KILLED"
    return "INVALID"


def main(run_baseline: bool = True) -> int:
    t_start = time.time()
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "src"
        shutil.copytree(ROOT / "src", src)
        imported = _imported_path(src, tmp)
        if not imported.startswith(os.path.realpath(str(src))):
            print(f"BASELINE INVALID: medtrace imported from {imported}, not from the temporary copy")
            return 2
        proc = _run_pytest(src, tmp, Path(tmp) / "baseline.xml") if run_baseline else None
        if proc is not None and proc.returncode != 0:
            print("BASELINE FAILED: the unmodified test suite does not pass; mutation results would be meaningless")
            print(proc.stdout[-3000:], proc.stderr[-2000:])
            return 2
        if proc is not None:
            print(f"baseline: unmodified suite passes ({_junit_counts(Path(tmp) / 'baseline.xml')})")
    results = []
    for i, (area, desc, fname, old, new) in enumerate(MUTATIONS, 1):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "src"
            shutil.copytree(ROOT / "src", src)
            target = src / "medtrace" / fname
            text = target.read_text(encoding="utf-8")
            if text.count(old) != 1:
                status, detail = "SKIPPED", f"anchor found {text.count(old)} times"
            else:
                target.write_text(text.replace(old, new), encoding="utf-8")
                assert new in target.read_text(encoding="utf-8")
                imported = _imported_path(src, tmp)
                if not imported.startswith(os.path.realpath(str(src))):
                    status, detail = "INVALID", f"imported {imported} instead of the mutated copy"
                else:
                    junit = Path(tmp) / "r.xml"
                    proc = _run_pytest(src, tmp, junit)
                    counts = _junit_counts(junit)
                    status = classify(proc, counts)
                    first = next((ln for ln in proc.stdout.splitlines() if ln.startswith(("FAILED", "ERROR"))), "")
                    detail = f"exit={proc.returncode} {counts} {first[:80]}"
            print(f"[{i:2d}] {status:8s} {area:12s} {desc}  {detail}", flush=True)
            results.append((area, desc, status))
    n = len(results)
    by = {k: sum(1 for r in results if r[2] == k) for k in STATUS_HELP}
    print(f"\n{by['KILLED']}/{n} KILLED, {by['SURVIVED']} SURVIVED, {by['INVALID']} INVALID, {by['SKIPPED']} SKIPPED "
          f"({time.time() - t_start:.0f}s)")
    for k, v in STATUS_HELP.items():
        print(f"  {k:8s} {v}")
    return 0 if by["KILLED"] == n else 1


if __name__ == "__main__":
    sys.exit(main())
