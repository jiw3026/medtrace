"""Evaluate MedTrace (or any verifier) on MedTrace-Bench.

Usage: python benchmark/evaluate.py [--data benchmark/data/medtrace_bench_v0.1.jsonl] [--out benchmark/results]

Metrics: accuracy, macro-F1, per-class precision/recall/F1, confusion matrix, False Support Rate (expected status is
not SUPPORTED but the verifier returned SUPPORTED), error detection recall (injected errors returned as
CONTRADICTED), non-support rate on injected errors (injected errors NOT returned as SUPPORTED), verification coverage
(verifiable cases that did not come back NOT_VERIFIABLE), time and peak memory.
To evaluate another verifier, replace `predict()`.
"""
from __future__ import annotations

import argparse
import collections
import json
import platform
import sys
import time
import tracemalloc
from pathlib import Path

HERE = Path(__file__).resolve().parent
STATUSES = ["SUPPORTED", "CONTRADICTED", "INSUFFICIENT_EVIDENCE", "CONFLICTING_EVIDENCE", "NOT_VERIFIABLE"]
ERROR_CATEGORIES = {"numeric_error", "unit_error", "temporal_error", "identity_error", "trend_error"}


def predict(case, auditor):
    rep = auditor.verify([dict(case["claim"], claim_id=case["case_id"])], case["clinical_records"],
                         patient_id=case["patient_id"], encounter_id=case.get("encounter_id"), as_of=case["as_of"])
    r = rep[0]
    return r.status.value, r.rule


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", type=Path, default=HERE / "data" / "medtrace_bench_v0.1.jsonl")
    ap.add_argument("--out", type=Path, default=HERE / "results")
    a = ap.parse_args()
    import medtrace
    from medtrace import Auditor
    cases = [json.loads(line) for line in a.data.read_text(encoding="utf-8").splitlines() if line.strip()]
    auditor = Auditor()
    tracemalloc.start()
    t0 = time.perf_counter()
    rows = []
    for c in cases:
        got, rule = predict(c, auditor)
        rows.append((c, got, rule))
    elapsed = time.perf_counter() - t0
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    conf = collections.Counter((c["expected_status"], got) for c, got, _ in rows)
    n = len(rows)
    acc = sum(v for (e, g), v in conf.items() if e == g) / n
    per_class = {}
    for s in STATUSES:
        tp = conf[(s, s)]
        fp = sum(v for (e, g), v in conf.items() if g == s and e != s)
        fn = sum(v for (e, g), v in conf.items() if e == s and g != s)
        p = tp / (tp + fp) if tp + fp else 0.0
        r = tp / (tp + fn) if tp + fn else 0.0
        per_class[s] = {"precision": round(p, 4), "recall": round(r, 4),
                        "f1": round(2 * p * r / (p + r), 4) if p + r else 0.0, "support": tp + fn}
    neg = [x for x in rows if x[0]["expected_status"] != "SUPPORTED"]
    err = [x for x in rows if x[0]["category"] in ERROR_CATEGORIES]
    verifiable = [x for x in rows if x[0]["expected_status"] != "NOT_VERIFIABLE"]
    by_cat = collections.defaultdict(lambda: [0, 0])
    for c, got, _ in rows:
        by_cat[f"{c['category']}/{c['subcategory']}"][0] += got == c["expected_status"]
        by_cat[f"{c['category']}/{c['subcategory']}"][1] += 1
    res = {
        "verifier": f"medtrace {medtrace.__version__}", "dataset": a.data.name, "cases": n,
        "accuracy": round(acc, 4),
        "macro_f1": round(sum(v["f1"] for v in per_class.values()) / len(per_class), 4),
        "false_support_rate": round(sum(1 for _, g, _ in neg if g == "SUPPORTED") / len(neg), 4),
        "false_support_count": sum(1 for _, g, _ in neg if g == "SUPPORTED"),
        "error_detection_recall": round(sum(1 for _, g, _ in err if g == "CONTRADICTED") / len(err), 4),
        "injected_error_non_support_rate": round(sum(1 for _, g, _ in err if g != "SUPPORTED") / len(err), 4),
        "verification_coverage": round(sum(1 for _, g, _ in verifiable if g != "NOT_VERIFIABLE") / len(verifiable), 4),
        "per_class": per_class,
        "confusion_matrix": {e: {g: conf[(e, g)] for g in STATUSES} for e in STATUSES},
        "per_subcategory_accuracy": {k: round(v[0] / v[1], 4) for k, v in sorted(by_cat.items())},
        "time_total_s": round(elapsed, 3), "time_per_case_ms": round(1000 * elapsed / n, 3),
        "peak_python_alloc_mb": round(peak / 1e6, 2),
        "environment": {"python": platform.python_version(), "platform": platform.platform()},
    }
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "results.json").write_text(json.dumps(res, indent=2), encoding="utf-8")
    mism = [{"case_id": c["case_id"], "expected": c["expected_status"], "got": g, "rule": r, "rationale": c["rationale"]}
            for c, g, r in rows if g != c["expected_status"]]
    (a.out / "mismatches.json").write_text(json.dumps(mism, indent=2), encoding="utf-8")
    md = [f"# MedTrace-Bench v0.1 results - {res['verifier']}", "",
          "| metric | value |", "|---|---|"]
    md += [f"| {k} | {v} |" for k, v in res.items() if not isinstance(v, dict)]
    md += ["", "| class | precision | recall | F1 | support |", "|---|---|---|---|---|"]
    md += [f"| {s} | {v['precision']} | {v['recall']} | {v['f1']} | {v['support']} |" for s, v in per_class.items()]
    md += ["", "Confusion matrix (rows = expected, columns = predicted):", "",
           "| expected \\ predicted | " + " | ".join(STATUSES) + " |", "|---" * (len(STATUSES) + 1) + "|"]
    md += [f"| {e} | " + " | ".join(str(res['confusion_matrix'][e][g]) for g in STATUSES) + " |" for e in STATUSES]
    md += ["", "| category/subcategory | accuracy |", "|---|---|"]
    md += [f"| {k} | {v} |" for k, v in res["per_subcategory_accuracy"].items()]
    md += ["", f"Mismatches: {len(mism)} (see mismatches.json)"]
    (a.out / "RESULTS.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md[:16]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
