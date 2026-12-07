"""Sanity-check MedTrace-Bench labels with simple invariants (independent of MedTrace).

The generator fixes labels by construction; this script re-derives the key fact behind each label directly from
the records (e.g. "the claimed value is not the latest value") to catch generator bugs. It found one in v0.1 drafts:
an 'outdated value' case whose latest value happened to equal the oldest one.
Usage: python benchmark/check_bench.py [path]   (exit 1 on any violation)
"""
from __future__ import annotations

import json
import sys
from pathlib import Path


def num(s):
    return float(s)


def latest(records, pid, enc=None):
    rs = [r for r in records if r["patient_id"] == pid and (enc is None or r["encounter_id"] == enc)]
    return max(rs, key=lambda r: r["measured_at"]) if rs else None


def check(c):
    recs, claim, pid = c["clinical_records"], c["claim"], c["patient_id"]
    sub = c["subcategory"]
    own = [r for r in recs if r["patient_id"] == pid]
    if sub in ("latest_exact", "outdated_value", "perturbed", "decimal_shift"):
        lt = latest(recs, pid)
        same = abs(num(lt["value"]) - num(claim["value"])) < 1e-9
        if sub == "latest_exact" and not same:
            return "claim does not equal the latest value"
        if sub != "latest_exact" and same:
            return "claim equals the latest value"
        if sub in ("perturbed", "decimal_shift") and abs(num(lt["value"]) - num(claim["value"])) < 0.05 * abs(num(lt["value"])):
            return "perturbation too small to be unambiguous"
    if sub == "result_not_yet_available":
        late = [r for r in own if r["available_at"] > c["as_of"] >= r["measured_at"]]
        if not late or late[0]["value"] != claim["value"]:
            return "claimed value is not the late-reported one"
        if any(r["value"] == claim["value"] for r in own if r["available_at"] <= c["as_of"]):
            return "claimed value was also available in time"
    if sub == "claim_after_as_of" and not claim["observed_at"] > c["as_of"]:
        return "observed_at not after as_of"
    if sub == "claim_names_other_patient" and claim.get("patient_id") in (None, pid):
        return "claim does not name another patient"
    if sub == "value_from_previous_admission":
        cur = [r for r in own if r["encounter_id"] == c["encounter_id"]]
        if any(r["value"] == claim["value"] for r in cur):
            return "value also present in the current admission"
    if sub == "wrong_direction":
        a, b = num(own[0]["value"]), num(own[-1]["value"])
        if (b > a) == (claim["direction"] == "increasing") or abs(b - a) < 0.2 * min(abs(a), abs(b)):
            return "direction not clearly opposite"
    if sub == "stable_with_excursion":
        vals = [num(r["value"]) for r in own]
        if max(vals) - min(vals) <= num(claim["threshold"]):
            return "no excursion beyond threshold"
    if sub == "no_record_of_test" and any(r["concept"] == claim["concept"] for r in own):
        return "patient has a record of the test"
    if sub == "value_only_in_other_patient" and own:
        return "patient has own records"
    if sub == "single_point_trend" and len({r["measured_at"] for r in own}) != 1:
        return "more than one time point"
    if sub == "right_value_wrong_time" and any(r["measured_at"] == claim["observed_at"] for r in own):
        return "record exists at the claimed time"
    if sub == "same_time_disagreement":
        if len({r["measured_at"] for r in own}) != 1 or len({r["value"] for r in own}) != 2:
            return "not a same-time disagreement"
        if claim["value"] not in {r["value"] for r in own}:
            return "claim matches neither record"
    return None


def main() -> int:
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "data" / "medtrace_bench_v0.1.jsonl"
    cases = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    bad = [(c["case_id"], c["subcategory"], why) for c in cases if (why := check(c))]
    ids = [c["case_id"] for c in cases]
    if len(set(ids)) != len(ids):
        bad.append(("-", "-", "duplicate case ids"))
    for b in bad:
        print("VIOLATION", *b)
    print(f"{len(cases)} cases checked, {len(bad)} violation(s)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
