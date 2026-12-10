# Unit and concept rules: references

MedTrace's conversion constants are checked by `scripts/check_unit_constants.py` (also run in CI and as a test)
**without using MedTrace's conversion code**:

* Molar masses are recomputed from IUPAC standard atomic weights (abridged values, 2021) and molecular formulas
  (glucose C6H12O6, creatinine C4H7N3O, urea CH4N2O, uric acid C5H4N4O3, lactic acid C3H6O3, bilirubin
  C33H36N4O6 (total and direct), cholesterol C27H46O (total, HDL, LDL), iron Fe, cobalamin C63H88CoN14O14P,
  folic acid C19H19N7O6, phosphate expressed as P, BUN expressed as N2 = mmol of urea).
* Derived mg/dL → SI factors are compared with the conventional clinical SI conversion factors (e.g. glucose
  0.05551, creatinine 88.42, calcium 0.2495, magnesium 0.4114, phosphate 0.3229, bilirubin 17.10, cholesterol
  0.02586, triglycerides 0.01129, uric acid 59.48, BUN→urea 0.357, hemoglobin monomer 0.6206).
* Valences (Na⁺, K⁺, Cl⁻, HCO₃⁻, base excess, total CO₂ = 1; Ca²⁺, Mg²⁺ = 2) are checked for mEq/L ↔ mmol/L.

## Supported vs. impossible

`NOT_VERIFIABLE` with rule `unit.incompatible` means **"not supported by the current concept definition"**,
not "physically impossible". Examples:

| claim | status | why |
|---|---|---|
| potassium in mg/dL | converted (since review 3) | physically valid via molar mass 39.098 g/mol; a value written in mg/dL that was really mmol/L is therefore `CONTRADICTED` |
| potassium in U/L or % | `NOT_VERIFIABLE` | no meaningful conversion |
| HbA1c % ↔ mmol/mol | `NOT_VERIFIABLE` | IFCC↔NGSP master equation is affine with lot/assay caveats; deliberately not implemented |
| albumin g/dL ↔ µmol/L | `NOT_VERIFIABLE` | molar conversion of proteins is rarely reported; not implemented |
| U/L ↔ µkat/L | converted | 1 µkat/L = 60 U/L (definition of the katal) |
| fL ↔ µm³, pg, s ↔ sec, mm/h ↔ mm/hr | converted (0.2.0) | same quantity, different spelling or SI prefix |
| WBC differential % ↔ absolute count | `NOT_VERIFIABLE` | different concepts; the conversion needs the WBC count from another row |
| eGFR (MDRD) ↔ eGFR (CKD-EPI 2021) | never compared | different equations are different concepts; a bare "eGFR" is not registered |
| mL/min/1.73 m² ↔ mL/min | `NOT_VERIFIABLE` | body-surface normalisation needs the patient's BSA |
| mOsm/kg ↔ mOsm/L | `NOT_VERIFIABLE` | osmolality vs osmolarity; not interconvertible without water content |

To support another unit, register or replace the concept with the extra dimension and constant
(`ConceptRegistry.register`) and add a reference to this table.
