"""Real-world validation of MedTrace on the MIMIC-IV Clinical Database Demo v2.2 (PhysioNet, open access).

Download the demo yourself (no credentialing needed) and point this script at it:

    wget -r -N -c -np https://physionet.org/files/mimic-iv-demo/2.2/      # or download hosp/ manually
    python validation/validate_mimic_demo.py --data-dir physionet.org/files/mimic-iv-demo/2.2 --out mimic_out

For the full credentialed MIMIC-IV (e.g. 3.1, ~158 million lab rows) use a random patient sample; labevents is then
streamed and only the sampled patients' rows are kept in memory:

    python validation/validate_mimic_demo.py --data-dir .../mimiciv/3.1 --max-subjects 2000 --out mimic31_out

It reports
  A. data compatibility: loading, missingness, units, concept coverage, timestamps, patients/admissions;
  B. error-injection evaluation on real records: claims are built from real lab rows, errors are injected, and the
     expected status is decided by an INDEPENDENT reference implemented in this file (it does not call MedTrace's
     matching, unit or temporal code); MedTrace's status is then compared with it;
  C. execution time and peak memory.

Only aggregate numbers are written to `summary.json` / `REPORT.md` (safe to share). Case-level details that contain
record ids and values go to `local_only_mismatches.jsonl` - do NOT publish that file (MIMIC data use terms).
Standard library only (plus medtrace).
"""
from __future__ import annotations

import argparse
import collections
import csv
import gzip
import json
import math
import random
import sys
import time
import tracemalloc
from datetime import datetime, timedelta
from pathlib import Path

import medtrace
from medtrace import Auditor, Status
from medtrace.loaders import MIMIC_IV_LABEVENTS_FIELD_MAP

# ---------------------------------------------------------------------------------------------------------------
# Independent reference table (written for this validation, not derived from MedTrace's registry):
# MIMIC label (fluid = Blood) -> (MedTrace concept name, units the reference accepts, alternative unit, factor)
# factor converts a value in the native unit to the alternative unit (published clinical SI factors).
REFERENCE = {
    "Potassium": ("potassium", {"mEq/L", "mmol/L"}, "mmol/L", 1.0),
    "Sodium": ("sodium", {"mEq/L", "mmol/L"}, "mmol/L", 1.0),
    "Chloride": ("chloride", {"mEq/L", "mmol/L"}, "mmol/L", 1.0),
    "Bicarbonate": ("bicarbonate", {"mEq/L", "mmol/L"}, "mmol/L", 1.0),
    "Anion Gap": ("anion gap", {"mEq/L", "mmol/L"}, "mmol/L", 1.0),
    "Glucose": ("glucose", {"mg/dL"}, "mmol/L", 1 / 18.016),
    "Creatinine": ("creatinine", {"mg/dL"}, "umol/L", 88.42),
    "Urea Nitrogen": ("bun", {"mg/dL"}, "mmol/L", 0.357),
    "Calcium, Total": ("calcium", {"mg/dL"}, "mmol/L", 0.2495),
    "Magnesium": ("magnesium", {"mg/dL"}, "mmol/L", 0.4114),
    "Phosphate": ("phosphate", {"mg/dL"}, "mmol/L", 0.3229),
    "Hemoglobin": ("hemoglobin", {"g/dL"}, "g/L", 10.0),
    "Hematocrit": ("hematocrit", {"%"}, "L/L", 0.01),
    "White Blood Cells": ("wbc", {"K/uL"}, "10^9/L", 1.0),
    "Platelet Count": ("platelets", {"K/uL"}, "10^9/L", 1.0),
    "Lactate": ("lactate", {"mmol/L"}, "mg/dL", 1 / 0.111),
    "Bilirubin, Total": ("total bilirubin", {"mg/dL"}, "umol/L", 17.1),
    "Albumin": ("albumin", {"g/dL"}, "g/L", 10.0),
    # added for 0.2.0 concepts
    "MCHC": ("mchc", {"g/dL"}, "g/L", 10.0),
    "MCV": ("mcv", {"fL"}, "um3", 1.0),
    "PT": ("pt", {"sec"}, "min", 1 / 60),
    "Alanine Aminotransferase (ALT)": ("alt", {"IU/L"}, "ukat/L", 1 / 60),
    "Asparate Aminotransferase (AST)": ("ast", {"IU/L"}, "ukat/L", 1 / 60),
    "Cholesterol, LDL, Calculated": ("ldl cholesterol", {"mg/dL"}, "mmol/L", 0.02586),
}
FMT = "%Y-%m-%d %H:%M:%S"


def read_gz_csv(path: Path):
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", encoding="utf-8", newline="") as fh:
        yield from csv.DictReader(fh)


def sample_subjects(data_dir: Path, n: int, rng: random.Random) -> set:
    """n distinct subject_ids drawn at random from admissions (patients with a hospital stay), else patients,
    else labevents itself. Sorted before sampling so the result depends only on the data and the seed."""
    for table in ("admissions", "patients", "labevents"):
        try:
            path = find(data_dir, table)
        except SystemExit:
            continue
        ids = sorted({r["subject_id"] for r in read_gz_csv(path)}, key=lambda x: (len(x), x))
        return set(rng.sample(ids, min(n, len(ids))))
    raise SystemExit("no table to sample subjects from")


def stream_labevents(path: Path, keep: set | None):
    """All rows (keep=None) or only rows whose subject_id is in `keep`; prints progress for large files."""
    opener = gzip.open if path.suffix == ".gz" else open
    out = []
    with opener(path, "rt", encoding="utf-8", newline="") as fh:
        reader = csv.reader(fh)
        header = next(reader)
        si = header.index("subject_id")
        for i, row in enumerate(reader, 1):
            if keep is None or row[si] in keep:
                out.append(dict(zip(header, row)))
            if i % 10_000_000 == 0:
                print(f"  ... {i:,} labevents rows read, {len(out):,} kept", file=sys.stderr, flush=True)
    return out


def find(data_dir: Path, name: str) -> Path:
    for cand in (data_dir / "hosp" / f"{name}.csv.gz", data_dir / "hosp" / f"{name}.csv",
                 data_dir / f"{name}.csv.gz", data_dir / f"{name}.csv"):
        if cand.exists():
            return cand
    raise SystemExit(f"cannot find {name}.csv(.gz) under {data_dir}")


def num(s):
    try:
        v = float(s)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


def decimals(s: str) -> int:
    s = s.strip()
    return len(s.split(".")[1]) if "." in s else 0


def fmt(v: float, d: int) -> str:
    return f"{v:.{d}f}"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data-dir", required=True, type=Path)
    ap.add_argument("--out", default="mimic_validation_out", type=Path)
    ap.add_argument("--per-category", type=int, default=100)
    ap.add_argument("--seed", type=int, default=20260101)
    ap.add_argument("--max-subjects", type=int, default=0,
                    help="random sample of patients for large datasets (0 = all patients)")
    ap.add_argument("--dataset-label", default="MIMIC-IV Demo",
                    help="name used in the report, e.g. 'MIMIC-IV 3.1'")
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    rng = random.Random(a.seed)
    tracemalloc.start()
    t0 = time.perf_counter()

    # ---------------- A. load ---------------------------------------------------------------------------------
    items = {r["itemid"]: r for r in read_gz_csv(find(a.data_dir, "d_labitems"))}
    keep = sample_subjects(a.data_dir, a.max_subjects, random.Random(a.seed)) if a.max_subjects else None
    raw_rows = stream_labevents(find(a.data_dir, "labevents"), keep)
    print(f"loaded {len(raw_rows):,} lab rows" + (f" for {len(keep):,} sampled patients" if keep else ""),
          file=sys.stderr, flush=True)
    t_load = time.perf_counter() - t0
    rows = []
    for r in raw_rows:
        it = items.get(r["itemid"], {})
        label, fluid = it.get("label", ""), it.get("fluid", "")
        r = dict(r)
        # Specimen is encoded in the concept: only blood specimens keep the plain label.
        r["label"] = label if fluid == "Blood" else f"{label} [{fluid or 'unknown fluid'}]"
        rows.append(r)
    ev = []
    for r in rows:
        mapped = {MIMIC_IV_LABEVENTS_FIELD_MAP.get(k, k): v for k, v in r.items() if k not in ("value",)}
        mapped["source_value"] = r.get("value")
        mapped["source"] = "mimic-iv/labevents"
        ev.append(mapped)
    aud = Auditor(assume_timezone="UTC")
    t1 = time.perf_counter()
    idx = aud.index(ev)
    t_index = time.perf_counter() - t1

    n = len(idx.records)
    c = collections.Counter()
    unit_unsupported = collections.Counter()
    concept_unsupported = collections.Counter()
    concept_supported = collections.Counter()
    turnaround = []
    for rec in idx.records:
        cid = rec.concept_id or ""
        if rec.value is None:
            c["missing_or_text_value"] += 1
        if rec.unit is None:
            c["unit_missing_or_unknown"] += 1
        if rec.measured is None:
            c["invalid_or_missing_charttime"] += 1
        if not rec.available_provided:
            c["missing_storetime"] += 1
        if rec.encounter is None:
            c["no_hadm_id"] += 1
        registered = bool(cid) and not cid.startswith("custom:")
        (concept_supported if registered else concept_unsupported)[rec.raw.concept] += 1
        if rec.value is not None and rec.unit is None and rec.raw.unit not in (None, ""):
            unit_unsupported[(rec.raw.concept, rec.raw.unit)] += 1
        ok_unit = False
        if registered and rec.unit is not None:
            ok_unit = (not rec.concept.dimensions) or rec.unit.dimension in rec.concept.dimensions
            if not ok_unit:
                unit_unsupported[(rec.raw.concept, rec.raw.unit)] += 1
        if registered and ok_unit and rec.value is not None and rec.measured is not None:
            c["fully_usable"] += 1
        if rec.measured and rec.available_provided and rec.available:
            turnaround.append((rec.available - rec.measured).total_seconds() / 60)
    data_issues = idx.issues(limit=0)["counts"]
    patients = {r.patient for r in idx.records}
    hadm = {r.encounter for r in idx.records if r.encounter}
    turnaround.sort()

    def pct(x):
        return round(100.0 * x / n, 2) if n else 0.0

    compat = {
        "rows": n, "distinct_itemids": len({r["itemid"] for r in rows}), "patients": len(patients),
        "admissions": len(hadm),
        "rows_numeric_value_pct": pct(n - c["missing_or_text_value"]),
        "rows_unit_parsed_pct": pct(n - c["unit_missing_or_unknown"]),
        "rows_with_storetime_pct": pct(n - c["missing_storetime"]),
        "rows_without_hadm_id_pct": pct(c["no_hadm_id"]),
        "rows_concept_registered_pct": pct(sum(concept_supported.values())),
        "rows_fully_usable_pct": pct(c["fully_usable"]),
        "distinct_concepts_registered": len(concept_supported),
        "distinct_concepts_unregistered": len(concept_unsupported),
        "turnaround_minutes_median": turnaround[len(turnaround) // 2] if turnaround else None,
        "turnaround_minutes_p90": turnaround[int(len(turnaround) * 0.9)] if turnaround else None,
        "storetime_before_charttime_rows": data_issues.get("available_before_measured", 0),
        "data_issue_counts": data_issues,
        "top_unregistered_concepts": concept_unsupported.most_common(25),
        "top_supported_concepts": concept_supported.most_common(25),
        "unsupported_unit_pairs": [[k[0], k[1], v] for k, v in unit_unsupported.most_common(25)],
    }

    # ---------------- B. error injection with independent reference ------------------------------------------
    groups = collections.defaultdict(list)  # (subject, label, charttime) -> rows
    by_subject_label = collections.defaultdict(list)
    for r in rows:
        if r["label"] in REFERENCE:
            groups[(r["subject_id"], r["label"], r["charttime"])].append(r)
            by_subject_label[(r["subject_id"], r["label"])].append(r)

    def clean(g):
        """Reference eligibility: every row at that time has a numeric valuenum, a unit the reference accepts and a
        valid charttime/storetime; all values identical (no same-time conflict); storetime >= charttime."""
        units = REFERENCE[g[0]["label"]][1]
        try:
            for r in g:
                ct, st = datetime.strptime(r["charttime"], FMT), datetime.strptime(r["storetime"], FMT)
                if num(r["valuenum"]) is None or r["valueuom"] not in units or st < ct:
                    return False
        except (ValueError, TypeError):
            return False
        return len({num(r["valuenum"]) for r in g}) == 1

    eligible = [g for g in groups.values() if clean(g)]
    rng.shuffle(eligible)
    subjects = sorted({r["subject_id"] for r in rows})
    cases = []

    def add(cat, claim, expected, as_of, why, rec):
        cases.append({"category": cat, "claim": claim, "expected": expected, "as_of": as_of, "why": why,
                      "record_id": rec["labevent_id"]})

    k = a.per_category
    for g in eligible:
        r = g[0]
        label, (concept, _, alt_unit, factor) = r["label"], REFERENCE[r["label"]]
        v, d = num(r["valuenum"]), decimals(r["valuenum"])
        ct, st = r["charttime"].replace(" ", "T") + "Z", r["storetime"].replace(" ", "T") + "Z"
        base = {"concept": concept, "observed_at": ct, "patient_id": r["subject_id"]}
        cnt = collections.Counter(x["category"] for x in cases)
        if cnt["correct"] < k:
            add("correct", dict(base, value=r["valuenum"].strip(), unit=r["valueuom"]), "SUPPORTED", st,
                "value and unit copied from the record; as_of = storetime", r)
        if cnt["numeric_error"] < k and abs(v) > 0:
            wrong = v * rng.choice([0.5, 1.5, 2.0]) + rng.choice([-1, 1]) * 10 ** (-d)
            add("numeric_error", dict(base, value=fmt(wrong, d), unit=r["valueuom"]), "CONTRADICTED", st,
                "value scaled by 0.5/1.5/2 (differs beyond rounding)", r)
        if cnt["unit_conversion"] < k:
            conv = v * factor
            dd = max(2, d + (2 if factor < 1 else 0))
            add("unit_conversion", dict(base, value=fmt(conv, dd), unit=alt_unit), "SUPPORTED", st,
                f"converted with published factor {factor:.5g}", r)
        if cnt["unit_error"] < k and abs(factor - 1.0) > 0.05 and abs(v * factor - v) > 2 * 10 ** (-d) + 0.05 * abs(v):
            add("unit_error", dict(base, value=r["valuenum"].strip(), unit=alt_unit), "CONTRADICTED", st,
                "native number written with the alternative unit (not converted)", r)
        if cnt["temporal_leakage"] < k:
            cdt, sdt = datetime.strptime(r["charttime"], FMT), datetime.strptime(r["storetime"], FMT)
            if sdt - cdt >= timedelta(minutes=2):
                as_of = (cdt + (sdt - cdt) / 2).strftime("%Y-%m-%dT%H:%M:%SZ")
                add("temporal_leakage", dict(base, value=r["valuenum"].strip(), unit=r["valueuom"]),
                    "CONTRADICTED", as_of, "as_of between charttime and storetime: result not yet available", r)
        if cnt["future_reference"] < k:
            as_of = (datetime.strptime(r["charttime"], FMT) - timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
            add("future_reference", dict(base, value=r["valuenum"].strip(), unit=r["valueuom"]), "CONTRADICTED",
                as_of, "claim refers to a time after as_of", r)
        if cnt["patient_mismatch"] < k:
            other = rng.choice([s for s in subjects if s != r["subject_id"]] or [r["subject_id"]])
            if other != r["subject_id"]:
                add("patient_mismatch", dict(base, value=r["valuenum"].strip(), unit=r["valueuom"],
                                             patient_id=other), "CONTRADICTED", st,
                    "claim names another patient than the verification target", r)
        if cnt["wrong_patient_record"] < k:
            other = rng.choice([s for s in subjects if s != r["subject_id"]] or [r["subject_id"]])
            if other != r["subject_id"] and not any(x["charttime"] == r["charttime"]
                                                    for x in by_subject_label.get((other, label), [])):
                claim = dict(base, value=r["valuenum"].strip(), unit=r["valueuom"])
                claim["patient_id"] = other
                cases.append({"category": "wrong_patient_record", "claim": claim, "expected": "INSUFFICIENT_EVIDENCE",
                              "as_of": st, "why": "value exists only in another patient's chart",
                              "record_id": r["labevent_id"], "target": other})
        if cnt["no_evidence"] < k:
            missing = [lb for lb in REFERENCE if not by_subject_label.get((r["subject_id"], lb))]
            if missing:
                lb = rng.choice(missing)
                add("no_evidence", dict(base, concept=REFERENCE[lb][0], value="1.0", unit=sorted(REFERENCE[lb][1])[0]),
                    "INSUFFICIENT_EVIDENCE", st, "patient has no record of this test", r)
        if cnt["unsupported_claim"] < k:
            add("unsupported_claim", {"kind": "text", "text": f"{label} might be abnormal", "patient_id": r["subject_id"]},
                "NOT_VERIFIABLE", st, "hedged free text", r)

    # run MedTrace
    t2 = time.perf_counter()
    confusion = collections.Counter()
    per_cat = collections.defaultdict(collections.Counter)
    mismatches = []
    for i, case in enumerate(cases):
        target = case.get("target", case["claim"].get("patient_id") if case["category"] != "patient_mismatch"
                          else None)
        if case["category"] == "patient_mismatch":
            target = next(x["subject_id"] for x in rows if x["labevent_id"] == case["record_id"])
        claim = dict(case["claim"], claim_id=f"case-{i}")
        if case["category"] in ("wrong_patient_record",):
            claim.pop("patient_id", None)
        res = aud.verify([claim], idx, patient_id=target, as_of=case["as_of"])[0]
        got = res.status.value
        confusion[(case["expected"], got)] += 1
        per_cat[case["category"]][got == case["expected"]] += 1
        if got != case["expected"]:
            mismatches.append({**case, "got": got, "rule": res.rule, "reason": res.reason, "flags": res.flags})
    t_verify = time.perf_counter() - t2
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    try:
        import resource
        maxrss_mb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (1024 if sys.platform != "darwin" else 1024 ** 2)
    except ImportError:  # Windows
        maxrss_mb = None

    labels = [s.value for s in Status]
    total = sum(confusion.values())
    correct = sum(v for (e, g), v in confusion.items() if e == g)
    not_supp = sum(v for (e, g), v in confusion.items() if e != "SUPPORTED")
    false_supp = sum(v for (e, g), v in confusion.items() if e != "SUPPORTED" and g == "SUPPORTED")
    errors = sum(v for (e, g), v in confusion.items() if e in ("CONTRADICTED",))
    detected = sum(v for (e, g), v in confusion.items() if e == "CONTRADICTED" and g == "CONTRADICTED")
    f1s = []
    for lab in labels:
        tp = confusion[(lab, lab)]
        fp = sum(v for (e, g), v in confusion.items() if g == lab and e != lab)
        fn = sum(v for (e, g), v in confusion.items() if e == lab and g != lab)
        if tp + fp + fn:
            p = tp / (tp + fp) if tp + fp else 0.0
            rc = tp / (tp + fn) if tp + fn else 0.0
            f1s.append(2 * p * rc / (p + rc) if p + rc else 0.0)
    evaluation = {
        "cases": total, "accuracy": round(correct / total, 4) if total else None,
        "macro_f1": round(sum(f1s) / len(f1s), 4) if f1s else None,
        "false_support_rate": round(false_supp / not_supp, 4) if not_supp else None,
        "false_support_count": false_supp,
        "contradiction_detection_recall": round(detected / errors, 4) if errors else None,
        "per_category_accuracy": {k: round(v[True] / (v[True] + v[False]), 4) for k, v in sorted(per_cat.items())},
        "per_category_n": {k: v[True] + v[False] for k, v in sorted(per_cat.items())},
        "confusion": {f"{e} -> {g}": v for (e, g), v in sorted(confusion.items())},
        "eligible_reference_groups": len(eligible),
    }
    perf = {"load_s": round(t_load, 2), "index_s": round(t_index, 2), "verify_s": round(t_verify, 2),
            "verify_ms_per_case": round(1000 * t_verify / total, 2) if total else None,
            "peak_python_alloc_mb": round(peak / 1e6, 1), "max_rss_mb": round(maxrss_mb, 1) if maxrss_mb else None}
    summary = {"medtrace_version": medtrace.__version__, "dataset": a.dataset_label, "seed": a.seed,
               "max_subjects": a.max_subjects or None,
               "compatibility": compat, "evaluation": evaluation, "performance": perf}
    (a.out / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    with open(a.out / "local_only_mismatches.jsonl", "w", encoding="utf-8") as fh:
        for m in mismatches:
            fh.write(json.dumps(m) + "\n")
    scope = (f"random sample of {a.max_subjects} patients (seed {a.seed})" if a.max_subjects
             else f"all patients (seed {a.seed})")
    lines = [f"# MedTrace {medtrace.__version__} - {a.dataset_label} validation", "",
             f"Scope: {scope}. Only aggregate numbers are reported.", "",
             "## A. Data compatibility", "", "| metric | value |", "|---|---|"]
    lines += [f"| {k} | {v} |" for k, v in compat.items() if not isinstance(v, (list, dict))]
    lines += ["", "Unregistered concepts (top): " + ", ".join(f"{k} ({v})" for k, v in compat["top_unregistered_concepts"][:15]),
              "", "Unsupported (concept, unit) pairs: " + (", ".join(f"{a_} [{b}] ({c_})" for a_, b, c_ in
                                                                   compat["unsupported_unit_pairs"][:15]) or "none"),
              "", "## B. Error-injection evaluation (independent reference labels)", "", "| metric | value |", "|---|---|"]
    lines += [f"| {k} | {v} |" for k, v in evaluation.items() if not isinstance(v, dict)]
    lines += ["", "| category | n | accuracy |", "|---|---|---|"]
    lines += [f"| {k} | {evaluation['per_category_n'][k]} | {v} |" for k, v in evaluation["per_category_accuracy"].items()]
    lines += ["", "Confusion (expected -> MedTrace):", ""] + [f"- {k}: {v}" for k, v in evaluation["confusion"].items()]
    lines += ["", "## C. Performance", ""] + [f"- {k}: {v}" for k, v in perf.items()]
    lines += ["", f"Mismatching cases: {len(mismatches)} (details in local_only_mismatches.jsonl - do not publish)."]
    (a.out / "REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
