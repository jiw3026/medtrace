"""Synthetic patients for the LLM-audit example (no real data). Usage: python make_patients.py > patients.json"""
import json
import random
from datetime import datetime, timedelta, timezone

LABS = [("potassium", "mmol/L", 1, 3.2, 6.2), ("sodium", "mmol/L", 0, 128, 148), ("creatinine", "mg/dL", 1, 0.6, 3.8),
        ("glucose", "mg/dL", 0, 70, 280), ("hemoglobin", "g/dL", 1, 7.5, 15.5), ("lactate", "mmol/L", 1, 0.7, 5.5),
        ("wbc", "10^9/L", 1, 3.0, 22.0)]


def main(seed=11, n=20):
    r = random.Random(seed)
    patients = []
    for p in range(n):
        pid, enc = f"SP{p + 1:03d}", f"ADM{p + 1:03d}"
        t0 = datetime(2026, 5, 1, 6, tzinfo=timezone.utc) + timedelta(days=r.randint(0, 60))
        as_of = t0 + timedelta(hours=30)
        recs = []
        for lab, unit, d, lo, hi in r.sample(LABS, r.randint(4, 6)):
            for k in range(r.randint(2, 4)):
                mt = t0 + timedelta(hours=8 * k + r.randint(0, 2))
                late = (k == 3) or (r.random() < 0.15 and k > 0)
                av = mt + (timedelta(hours=6) if late else timedelta(minutes=r.randint(30, 90)))
                v = round(r.uniform(lo, hi), d)
                recs.append({"record_id": f"{pid}-{lab}-{k + 1}", "patient_id": pid, "encounter_id": enc,
                             "concept": lab, "value": f"{v:.{d}f}", "unit": unit,
                             "measured_at": mt.strftime("%Y-%m-%dT%H:%M:%SZ"),
                             "available_at": av.strftime("%Y-%m-%dT%H:%M:%SZ"), "source": "lab"})
        lab, unit, d, lo, hi = r.choice(LABS)
        recs.append({"record_id": f"{pid}-{lab}-prev", "patient_id": pid, "encounter_id": f"OLD{p + 1:03d}",
                     "concept": lab, "value": f"{r.uniform(lo, hi):.{d}f}", "unit": unit,
                     "measured_at": (t0 - timedelta(days=120)).strftime("%Y-%m-%dT%H:%M:%SZ"),
                     "available_at": (t0 - timedelta(days=120, hours=-1)).strftime("%Y-%m-%dT%H:%M:%SZ"),
                     "source": "lab"})
        recs.sort(key=lambda x: x["measured_at"])
        patients.append({"patient_id": pid, "encounter_id": enc, "as_of": as_of.strftime("%Y-%m-%dT%H:%M:%SZ"),
                         "records": recs})
    print(json.dumps(patients, indent=1))


if __name__ == "__main__":
    main()
