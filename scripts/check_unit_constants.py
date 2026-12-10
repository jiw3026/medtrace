"""Independent check of MedTrace's clinical conversion constants.

Molar masses are recomputed from IUPAC standard atomic weights (abridged, 2021) and molecular formulas, and the
resulting conventional->SI factors are compared with commonly published clinical conversion factors. This script
does not use MedTrace's conversion code; it only reads the constants from the concept registry.

Usage: python scripts/check_unit_constants.py   (exit code 1 on any disagreement)
"""
from __future__ import annotations

import re
import sys

from medtrace import default_registry

ATOMIC_WEIGHT = {"H": 1.008, "C": 12.011, "N": 14.007, "O": 15.999, "P": 30.974, "Na": 22.990, "K": 39.098,
                 "Cl": 35.45, "Ca": 40.078, "Mg": 24.305, "Fe": 55.845, "Co": 58.933}

FORMULA = {
    "sodium": "Na", "potassium": "K", "chloride": "Cl", "calcium": "Ca", "ionized calcium": "Ca", "magnesium": "Mg",
    "phosphate": "P", "glucose": "C6H12O6", "creatinine": "C4H7N3O", "urea": "CH4N2O", "bun": "N2",
    "uric acid": "C5H4N4O3", "lactate": "C3H6O3", "total bilirubin": "C33H36N4O6", "total cholesterol": "C27H46O",
    "direct bilirubin": "C33H36N4O6", "hdl cholesterol": "C27H46O", "ldl cholesterol": "C27H46O", "iron": "Fe",
    "vitamin b12": "C63H88CoN14O14P", "folate": "C19H19N7O6",
}
# Published conventional -> SI factors (mg/dL -> mmol/L or umol/L), as used in clinical SI conversion tables.
PUBLISHED = {
    "glucose": (0.05551, "mmol/L per mg/dL"), "creatinine": (88.42, "umol/L per mg/dL"),
    "calcium": (0.2495, "mmol/L per mg/dL"), "magnesium": (0.4114, "mmol/L per mg/dL"),
    "phosphate": (0.3229, "mmol/L per mg/dL"), "total bilirubin": (17.10, "umol/L per mg/dL"),
    "total cholesterol": (0.02586, "mmol/L per mg/dL"), "triglycerides": (0.01129, "mmol/L per mg/dL"),
    "uric acid": (59.48, "umol/L per mg/dL"), "bun": (0.357, "mmol/L urea per mg/dL BUN"),
    "lactate": (0.111, "mmol/L per mg/dL"), "hemoglobin": (0.6206, "mmol/L (monomer) per g/dL"),
    "ldl cholesterol": (0.02586, "mmol/L per mg/dL"), "hdl cholesterol": (0.02586, "mmol/L per mg/dL"),
    "direct bilirubin": (17.10, "umol/L per mg/dL"), "iron": (179.1, "umol/L per mg/dL (0.1791 per ug/dL)"),
}
VALENCE = {"sodium": 1, "potassium": 1, "chloride": 1, "bicarbonate": 1, "anion gap": 1, "calcium": 2,
           "ionized calcium": 2, "magnesium": 2, "base excess": 1, "total co2": 1}


def mass(formula: str) -> float:
    total = 0.0
    for el, n in re.findall(r"([A-Z][a-z]?)(\d*)", formula):
        total += ATOMIC_WEIGHT[el] * (int(n) if n else 1)
    return total


def main() -> int:
    reg = default_registry()
    bad = 0
    print(f"{'concept':<18} {'registry':>10} {'reference':>10} {'rel.diff':>9}  check")
    for cid, f in FORMULA.items():
        c = reg.get(cid)
        ref = mass(f)
        diff = abs(c.molar_mass - ref) / ref
        ok = diff < 1e-3
        bad += not ok
        print(f"{cid:<18} {c.molar_mass:>10.4f} {ref:>10.4f} {diff:>9.2e}  {'OK' if ok else 'MISMATCH'} ({f})")
    print()
    for cid, (factor, desc) in PUBLISHED.items():
        c = reg.get(cid)
        derived = (10.0 / c.molar_mass) * (1000.0 if desc.startswith("umol") else 1.0)
        if cid == "hemoglobin":
            derived = 10.0 / c.molar_mass * 1000.0
        diff = abs(derived - factor) / factor
        ok = diff < 5e-3
        bad += not ok
        print(f"{cid:<18} derived {derived:>9.5f}  published {factor:>9.5f} {desc:<28} {'OK' if ok else 'MISMATCH'}")
    print()
    for cid, z in VALENCE.items():
        c = reg.get(cid)
        ok = c.valence == z
        bad += not ok
        print(f"{cid:<18} valence {c.valence} (expected {z}) {'OK' if ok else 'MISMATCH'}")
    print(f"\n{'ALL CONSTANTS AGREE' if not bad else f'{bad} DISAGREEMENT(S)'}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
