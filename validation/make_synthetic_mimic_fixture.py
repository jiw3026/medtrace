"""Create a SYNTHETIC dataset with the MIMIC-IV v2.2 hosp/labevents + d_labitems file layout.

Used only to test validate_mimic_demo.py end to end without real data. All values are random; it is not MIMIC
data and it is not a substitute for running the validation on the real demo.
"""
from __future__ import annotations

import csv
import gzip
import random
import sys
from datetime import datetime, timedelta
from pathlib import Path

ITEMS = [  # itemid, label, fluid, category, unit, mean, sd, decimals
    ("50971", "Potassium", "Blood", "Chemistry", "mEq/L", 4.2, 0.6, 1),
    ("50983", "Sodium", "Blood", "Chemistry", "mEq/L", 139, 4, 0),
    ("50902", "Chloride", "Blood", "Chemistry", "mEq/L", 102, 4, 0),
    ("50882", "Bicarbonate", "Blood", "Chemistry", "mEq/L", 24, 3, 0),
    ("50868", "Anion Gap", "Blood", "Chemistry", "mEq/L", 14, 3, 0),
    ("50931", "Glucose", "Blood", "Chemistry", "mg/dL", 120, 35, 0),
    ("51478", "Glucose", "Urine", "Chemistry", "mg/dL", 20, 30, 0),
    ("50912", "Creatinine", "Blood", "Chemistry", "mg/dL", 1.1, 0.5, 1),
    ("51006", "Urea Nitrogen", "Blood", "Chemistry", "mg/dL", 20, 9, 0),
    ("50893", "Calcium, Total", "Blood", "Chemistry", "mg/dL", 8.9, 0.6, 1),
    ("50960", "Magnesium", "Blood", "Chemistry", "mg/dL", 2.0, 0.3, 1),
    ("50970", "Phosphate", "Blood", "Chemistry", "mg/dL", 3.4, 0.8, 1),
    ("51222", "Hemoglobin", "Blood", "Hematology", "g/dL", 10.5, 1.8, 1),
    ("51221", "Hematocrit", "Blood", "Hematology", "%", 32, 5, 1),
    ("51301", "White Blood Cells", "Blood", "Hematology", "K/uL", 9.5, 3.5, 1),
    ("51265", "Platelet Count", "Blood", "Hematology", "K/uL", 220, 80, 0),
    ("50813", "Lactate", "Blood", "Blood Gas", "mmol/L", 1.8, 0.8, 1),
    ("50885", "Bilirubin, Total", "Blood", "Chemistry", "mg/dL", 0.9, 0.6, 1),
    ("50862", "Albumin", "Blood", "Chemistry", "g/dL", 3.3, 0.5, 1),
    ("51237", "INR(PT)", "Blood", "Hematology", "", 1.2, 0.3, 1),
    ("51491", "pH", "Urine", "Hematology", "units", 6.0, 0.6, 1),
    ("51133", "Absolute Lymphocyte Count", "Blood", "Hematology", "#/uL", 1500, 500, 0),
    ("50820", "pH", "Blood", "Blood Gas", "units", 7.38, 0.06, 2),
]
COLS = ["labevent_id", "subject_id", "hadm_id", "specimen_id", "itemid", "order_provider_id", "charttime",
        "storetime", "value", "valuenum", "valueuom", "ref_range_lower", "ref_range_upper", "flag", "priority",
        "comments"]


def main(out: Path, n_patients: int = 40, seed: int = 7) -> None:
    rng = random.Random(seed)
    hosp = out / "hosp"
    hosp.mkdir(parents=True, exist_ok=True)
    with gzip.open(hosp / "d_labitems.csv.gz", "wt", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["itemid", "label", "fluid", "category"])
        for it in ITEMS:
            w.writerow(it[:4])
    rid = 1
    with gzip.open(hosp / "labevents.csv.gz", "wt", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(COLS)
        for p in range(n_patients):
            subject = str(10000000 + p)
            start = datetime(2150, 1, 1) + timedelta(days=rng.randint(0, 3000))
            for adm in range(rng.randint(1, 3)):
                hadm = "" if rng.random() < 0.1 else str(20000000 + p * 10 + adm)
                t = start + timedelta(days=60 * adm)
                for _draw in range(rng.randint(3, 12)):
                    t += timedelta(hours=rng.choice([4, 6, 8, 12, 24]))
                    specimen = str(rng.randint(10 ** 7, 10 ** 8))
                    for it in rng.sample(ITEMS, rng.randint(4, len(ITEMS))):
                        itemid, label, fluid, cat, unit, mu, sd, d = it
                        v = max(0.0, rng.gauss(mu, sd))
                        txt = f"{v:.{d}f}"
                        valuenum, value = txt, txt
                        if rng.random() < 0.03:
                            valuenum, value = "", "___"
                        storetime = (t + timedelta(minutes=rng.randint(15, 240))).strftime("%Y-%m-%d %H:%M:%S")
                        if rng.random() < 0.05:
                            storetime = ""
                        comments = "" if rng.random() < 0.97 else "Verified.\nRepeat specimen requested."
                        u = unit if rng.random() > 0.01 else ""
                        w.writerow([rid, subject, hadm, specimen, itemid, "", t.strftime("%Y-%m-%d %H:%M:%S"),
                                    storetime, value, valuenum, u, "", "", "", "ROUTINE", comments])
                        rid += 1


if __name__ == "__main__":
    main(Path(sys.argv[1] if len(sys.argv) > 1 else "synthetic_mimic_fixture"))
