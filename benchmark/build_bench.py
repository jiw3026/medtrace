"""Build MedTrace-Bench: synthetic claim/record cases with labels fixed by construction.

This script deliberately does NOT import medtrace. Each case is generated from an explicit recipe (e.g. "take the
latest value and scale it by 1.4"), and the expected status follows from the recipe and the labelling policy in
DATASET_CARD.md - never from running MedTrace. All data are synthetic.

Usage: python benchmark/build_bench.py [--seed 20260301] [--out benchmark/data]
"""
from __future__ import annotations

import argparse
import json
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

# analyte: (display, native unit, decimals, low, high, alternative unit, factor native->alt, alt decimals)
ANALYTES = {
    "potassium": ("Potassium", "mmol/L", 1, 3.0, 6.5, "mEq/L", 1.0, 1),
    "sodium": ("Sodium", "mmol/L", 0, 120, 160, "mEq/L", 1.0, 0),
    "glucose": ("Glucose", "mg/dL", 0, 60, 300, "mmol/L", 1 / 18.016, 2),
    "creatinine": ("Creatinine", "mg/dL", 1, 0.5, 4.0, "umol/L", 88.42, 0),
    "calcium": ("Calcium", "mg/dL", 1, 7.5, 11.0, "mmol/L", 0.2495, 2),
    "hemoglobin": ("Hemoglobin", "g/dL", 1, 7.0, 16.0, "g/L", 10.0, 0),
    "bun": ("BUN", "mg/dL", 0, 8, 60, "mmol/L", 0.357, 1),
    "lactate": ("Lactate", "mmol/L", 1, 0.6, 6.0, "mg/dL", 1 / 0.111, 0),
    "wbc": ("WBC", "10^9/L", 1, 2.0, 25.0, "K/uL", 1.0, 1),
    "magnesium": ("Magnesium", "mg/dL", 1, 1.2, 3.6, "mmol/L", 0.4114, 2),
}
NONTRIVIAL = [k for k, v in ANALYTES.items() if abs(v[6] - 1.0) > 0.2]
UNSUPPORTED_UNIT = {"potassium": "U/L", "sodium": "%", "glucose": "U/L", "creatinine": "%", "hemoglobin": "U/L"}


class Gen:
    def __init__(self, seed: int) -> None:
        self.r = random.Random(seed)
        self.cases = []

    # ---------------------------------------------------------------- helpers
    def value(self, a, avoid=None):
        _, _, d, lo, hi, *_ = ANALYTES[a]
        for _ in range(1000):
            v = round(self.r.uniform(lo, hi), d)
            if avoid is None or all(abs(v - x) > max(0.04 * abs(x), 2 * 10 ** (-d)) for x in avoid):
                return v
        raise RuntimeError("could not draw a distinct value")

    @staticmethod
    def s(v, d):
        return f"{v:.{d}f}"

    def t0(self):
        return datetime(2026, 3, 1, tzinfo=timezone.utc) + timedelta(days=self.r.randint(0, 200),
                                                                     hours=self.r.randint(0, 6))

    @staticmethod
    def iso(t):
        return t.strftime("%Y-%m-%dT%H:%M:%SZ")

    def ids(self):
        return f"P{self.r.randint(10000, 99999)}", f"Q{self.r.randint(10000, 99999)}", f"E{self.r.randint(100, 999)}"

    def rec(self, rid, pid, enc, a, v, t, avail=None, unit=None):
        _, u, d, *_ = ANALYTES[a]
        return {"record_id": rid, "patient_id": pid, "encounter_id": enc, "concept": a,
                "value": self.s(v, d) if isinstance(v, float) or isinstance(v, int) else v, "unit": unit or u,
                "measured_at": self.iso(t), "available_at": self.iso(avail or t + timedelta(minutes=45))}

    def series(self, pid, enc, a, n, t, step_h=6, values=None):
        recs, vals = [], []
        for i in range(n):
            v = values[i] if values else self.value(a, avoid=vals or None)
            vals.append(v)
            recs.append(self.rec(f"r{i + 1}", pid, enc, a, v, t + timedelta(hours=step_h * i)))
        return recs, vals

    def add(self, cat, sub, records, claim, pid, as_of, expected, why, enc=None):
        self.cases.append({"case_id": f"MT-{len(self.cases) + 1:04d}", "category": cat, "subcategory": sub,
                           "patient_id": pid, "encounter_id": enc, "as_of": self.iso(as_of),
                           "clinical_records": records, "claim": claim, "expected_status": expected,
                           "rationale": why, "synthetic": True, "label_source": "construction"})

    def pick(self, pool=None):
        return self.r.choice(pool or list(ANALYTES))

    # ---------------------------------------------------------------- categories
    def correct(self):
        for i in range(200):
            a = self.pick()
            disp, u, d, lo, hi, au, f, ad = ANALYTES[a]
            pid, _, enc = self.ids()
            t = self.t0()
            recs, vals = self.series(pid, enc, a, self.r.randint(2, 4), t)
            last_t = t + timedelta(hours=6 * (len(recs) - 1))
            as_of = last_t + timedelta(hours=3)
            if i < 60:
                self.add("correct", "latest_exact", recs, {"concept": a, "value": self.s(vals[-1], d), "unit": u},
                         pid, as_of, "SUPPORTED", "claim equals the latest available value")
            elif i < 100:
                a = self.pick(NONTRIVIAL)
                disp, u, d, lo, hi, au, f, ad = ANALYTES[a]
                recs, vals = self.series(pid, enc, a, self.r.randint(2, 4), t)
                last_t = t + timedelta(hours=6 * (len(recs) - 1))
                self.add("correct", "latest_converted", recs,
                         {"concept": a, "value": self.s(vals[-1] * f, ad), "unit": au}, pid, last_t + timedelta(hours=3),
                         "SUPPORTED", f"latest value converted to {au} with factor {f:.5g}, rounded to {ad} decimals")
            elif i < 130:
                k = self.r.randrange(len(recs) - 1)
                self.add("correct", "observed_at_exact", recs,
                         {"concept": a, "value": self.s(vals[k], d), "unit": u, "observed_at": recs[k]["measured_at"]},
                         pid, as_of, "SUPPORTED", "claim equals the record measured at the stated time")
            elif i < 160:
                a = self.pick(["potassium", "creatinine", "hemoglobin", "lactate", "wbc"])
                disp, u, d, lo, hi, au, f, ad = ANALYTES[a]
                while True:
                    v2 = round(self.r.uniform(lo, hi), d + 1)
                    if abs((v2 * 10 ** (d + 1)) % 10 - 5) > 1.5:
                        break
                rec = self.rec("r1", pid, enc, a, 0.0, t)
                rec["value"] = self.s(v2, d + 1)
                self.add("correct", "rounded", [rec], {"concept": a, "value": self.s(round(v2, d), d), "unit": u},
                         pid, t + timedelta(hours=3), "SUPPORTED",
                         "claim is the record value rounded to one fewer decimal")
            elif i < 180:
                lo_v = self.value(a)
                hi_v = round(lo_v * self.r.uniform(1.3, 1.8), ANALYTES[a][2])
                up = self.r.random() < 0.5
                vals = [lo_v, round((lo_v + hi_v) / 2, d), hi_v] if up else [hi_v, round((lo_v + hi_v) / 2, d), lo_v]
                recs, _ = self.series(pid, enc, a, 3, t, values=vals)
                self.add("correct", "trend", recs,
                         {"kind": "trend", "concept": a, "direction": "increasing" if up else "decreasing"},
                         pid, t + timedelta(hours=15), "SUPPORTED", "clear monotone change of 30-80%")
            else:
                thr = round(vals[-1] * 0.8, d)
                self.add("correct", "comparator", recs,
                         {"concept": a, "value": self.s(thr, d), "unit": u, "comparator": ">"}, pid, as_of,
                         "SUPPORTED", "latest value is 20% above the stated bound")

    def numeric(self):
        for i in range(100):
            a = self.pick()
            disp, u, d, *_ = ANALYTES[a]
            pid, _, enc = self.ids()
            t = self.t0()
            recs, vals = self.series(pid, enc, a, self.r.randint(1, 3), t)
            as_of = t + timedelta(hours=6 * len(recs) + 3)
            true = vals[-1]
            if i < 20 and abs(true) >= 1:
                wrong, sub = true * 10, "decimal_shift"
            else:
                wrong, sub = true * self.r.choice([0.6, 0.75, 1.25, 1.5]), "perturbed"
            wrong = round(wrong, d)
            if abs(wrong - true) < max(0.1 * abs(true), 3 * 10 ** (-d)):
                wrong = round(true * 1.5 + 10 ** (-d) * 3, d)
            self.add("numeric_error", sub, recs, {"concept": a, "value": self.s(wrong, d), "unit": u}, pid, as_of,
                     "CONTRADICTED", f"latest value is {self.s(true, d)}; claim states {self.s(wrong, d)}")

    def unit(self):
        for _ in range(100):
            a = self.pick(NONTRIVIAL)
            disp, u, d, lo, hi, au, f, ad = ANALYTES[a]
            pid, _, enc = self.ids()
            t = self.t0()
            recs, vals = self.series(pid, enc, a, self.r.randint(1, 3), t)
            self.add("unit_error", "unconverted_number", recs, {"concept": a, "value": self.s(vals[-1], d), "unit": au},
                     pid, t + timedelta(hours=6 * len(recs) + 3), "CONTRADICTED",
                     f"number in {u} written with unit {au} without conversion (x{f:.4g})")

    def temporal(self):
        for i in range(100):
            a = self.pick()
            disp, u, d, *_ = ANALYTES[a]
            pid, _, enc = self.ids()
            t = self.t0()
            if i < 40:
                v1 = self.value(a)
                v2 = self.value(a, avoid=[v1])
                recs = [self.rec("r1", pid, enc, a, v1, t),
                        self.rec("r2", pid, enc, a, v2, t + timedelta(hours=6), avail=t + timedelta(hours=9))]
                self.add("temporal_error", "result_not_yet_available", recs, {"concept": a, "value": self.s(v2, d), "unit": u},
                         pid, t + timedelta(hours=7), "CONTRADICTED",
                         "claimed value was measured before as_of but reported 2 h after as_of")
            elif i < 70:
                recs, vals = self.series(pid, enc, a, 3, t)
                self.add("temporal_error", "outdated_value", recs, {"concept": a, "value": self.s(vals[0], d), "unit": u},
                         pid, t + timedelta(hours=15), "CONTRADICTED", "claim repeats the oldest value; latest differs")
            else:
                recs, vals = self.series(pid, enc, a, 2, t)
                self.add("temporal_error", "claim_after_as_of", recs,
                         {"concept": a, "value": self.s(vals[-1], d), "unit": u,
                          "observed_at": self.iso(t + timedelta(hours=30))}, pid, t + timedelta(hours=9),
                         "CONTRADICTED", "claim refers to a time 21 h after as_of")

    def identity(self):
        for i in range(100):
            a = self.pick()
            disp, u, d, *_ = ANALYTES[a]
            pid, other, enc = self.ids()
            t = self.t0()
            if i < 50:
                recs, vals = self.series(pid, enc, a, 2, t)
                self.add("identity_error", "claim_names_other_patient", recs,
                         {"concept": a, "value": self.s(vals[-1], d), "unit": u, "patient_id": other}, pid,
                         t + timedelta(hours=9), "CONTRADICTED", "claim is attributed to another patient")
            else:
                old_v = self.value(a)
                cur_v = self.value(a, avoid=[old_v])
                recs = [self.rec("r1", pid, "E-OLD", a, old_v, t - timedelta(days=90)),
                        self.rec("r2", pid, enc, a, cur_v, t)]
                self.add("identity_error", "value_from_previous_admission", recs,
                         {"concept": a, "value": self.s(old_v, d), "unit": u}, pid, t + timedelta(hours=3),
                         "CONTRADICTED", "claimed value is from a previous admission; current admission differs",
                         enc=enc)

    def trend(self):
        for i in range(100):
            a = self.pick()
            disp, u, d, *_ = ANALYTES[a]
            pid, _, enc = self.ids()
            t = self.t0()
            lo_v = self.value(a)
            hi_v = round(lo_v * self.r.uniform(1.3, 1.8), d)
            if i < 70:
                up = self.r.random() < 0.5
                vals = [lo_v, hi_v] if up else [hi_v, lo_v]
                recs, _ = self.series(pid, enc, a, 2, t, values=vals)
                self.add("trend_error", "wrong_direction", recs,
                         {"kind": "trend", "concept": a, "direction": "decreasing" if up else "increasing"}, pid,
                         t + timedelta(hours=9), "CONTRADICTED", "values move clearly in the opposite direction")
            else:
                vals = [lo_v, hi_v, lo_v]
                recs, _ = self.series(pid, enc, a, 3, t, values=vals)
                thr = round((hi_v - lo_v) * 0.3, d) or 10 ** (-d)
                self.add("trend_error", "stable_with_excursion", recs,
                         {"kind": "trend", "concept": a, "direction": "stable", "threshold": self.s(thr, d), "unit": u},
                         pid, t + timedelta(hours=15), "CONTRADICTED",
                         "claimed stable within a threshold but the value swings well beyond it")

    def insufficient(self):
        for i in range(100):
            a = self.pick()
            b = self.pick([x for x in ANALYTES if x != a])
            disp, u, d, *_ = ANALYTES[a]
            pid, other, enc = self.ids()
            t = self.t0()
            if i < 30:
                recs, _ = self.series(pid, enc, b, 2, t)
                self.add("insufficient_evidence", "no_record_of_test", recs,
                         {"concept": a, "value": self.s(self.value(a), d), "unit": u}, pid, t + timedelta(hours=9),
                         "INSUFFICIENT_EVIDENCE", "the patient has no record of this test")
            elif i < 55:
                v = self.value(a)
                recs = [self.rec("x1", other, "E-X", a, v, t)]
                self.add("insufficient_evidence", "value_only_in_other_patient", recs,
                         {"concept": a, "value": self.s(v, d), "unit": u}, pid, t + timedelta(hours=3),
                         "INSUFFICIENT_EVIDENCE", "the value exists only in another patient's chart")
            elif i < 75:
                recs, _ = self.series(pid, enc, a, 1, t)
                self.add("insufficient_evidence", "single_point_trend", recs,
                         {"kind": "trend", "concept": a, "direction": self.r.choice(["increasing", "decreasing"])},
                         pid, t + timedelta(hours=3), "INSUFFICIENT_EVIDENCE", "a trend needs at least two time points")
            else:
                recs, vals = self.series(pid, enc, a, 1, t)
                self.add("insufficient_evidence", "right_value_wrong_time", recs,
                         {"concept": a, "value": self.s(vals[0], d), "unit": u,
                          "observed_at": self.iso(t - timedelta(hours=5))}, pid, t + timedelta(hours=3),
                         "INSUFFICIENT_EVIDENCE", "no record at the stated time (the value was measured 5 h later)")

    def conflicting(self):
        for _ in range(100):
            a = self.pick()
            disp, u, d, *_ = ANALYTES[a]
            pid, _, enc = self.ids()
            t = self.t0()
            v1 = self.value(a)
            v2 = self.value(a, avoid=[v1])
            recs = [self.rec("lab", pid, enc, a, v1, t), self.rec("poc", pid, enc, a, v2, t)]
            recs[1]["source"] = "point_of_care"
            self.add("conflicting_evidence", "same_time_disagreement", recs,
                     {"concept": a, "value": self.s(self.r.choice([v1, v2]), d), "unit": u}, pid, t + timedelta(hours=3),
                     "CONFLICTING_EVIDENCE", "two records at the same time disagree; the claim matches only one")

    def unsupported(self):
        for i in range(100):
            a = self.pick()
            disp, u, d, *_ = ANALYTES[a]
            pid, _, enc = self.ids()
            t = self.t0()
            recs, vals = self.series(pid, enc, a, 1, t)
            v = self.s(vals[0], d)
            if i < 25:
                claim, sub, why = {"kind": "text", "text": f"{disp} might be {v} {u}"}, "hedged_text", "hedged statement"
            elif i < 50:
                claim, sub, why = {"kind": "text", "text": f"{disp} is not {v} {u}"}, "negated_text", "negation"
            elif i < 75:
                claim, sub, why = {"concept": a, "value": v}, "missing_unit", "no unit for a unit-bearing test"
            else:
                a2 = self.pick(list(UNSUPPORTED_UNIT))
                recs, vals = self.series(pid, enc, a2, 1, t)
                claim = {"concept": a2, "value": self.s(vals[0], ANALYTES[a2][2]), "unit": UNSUPPORTED_UNIT[a2]}
                sub, why = "unsupported_unit", f"unit {UNSUPPORTED_UNIT[a2]} is not a valid unit for {a2}"
            self.add("unsupported_claim", sub, recs, claim, pid, t + timedelta(hours=3), "NOT_VERIFIABLE", why)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=20260301)
    ap.add_argument("--out", type=Path, default=Path(__file__).resolve().parent / "data")
    a = ap.parse_args()
    g = Gen(a.seed)
    for step in (g.correct, g.numeric, g.unit, g.temporal, g.identity, g.trend, g.insufficient, g.conflicting,
                 g.unsupported):
        step()
    a.out.mkdir(parents=True, exist_ok=True)
    with open(a.out / "medtrace_bench_v0.1.jsonl", "w", encoding="utf-8", newline="\n") as fh:
        for c in g.cases:
            fh.write(json.dumps(c, ensure_ascii=False, sort_keys=True) + "\n")
    rs = random.Random(a.seed + 1)
    sample = rs.sample(g.cases, 50)
    lines = ["# MedTrace-Bench v0.1 - manual review sample (50 random cases)", "",
             "Check each expected status against the records. Mark disagreements and open an issue.", ""]
    for c in sample:
        lines += [f"## {c['case_id']} - {c['category']} / {c['subcategory']}", "",
                  f"- patient: {c['patient_id']}  encounter restriction: {c['encounter_id'] or '-'}  as_of: {c['as_of']}",
                  f"- claim: `{json.dumps(c['claim'], ensure_ascii=False)}`",
                  f"- expected: **{c['expected_status']}** - {c['rationale']}", "", "| record | patient | enc | value | unit | measured | available |",
                  "|---|---|---|---|---|---|---|"]
        lines += [f"| {r['record_id']} | {r['patient_id']} | {r['encounter_id']} | {r['value']} | {r['unit']} | "
                  f"{r['measured_at']} | {r['available_at']} |" for r in c["clinical_records"]]
        lines += ["", "- [ ] agree   - [ ] disagree: ______", ""]
    (a.out / "review_sample.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"wrote {len(g.cases)} cases to {a.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
