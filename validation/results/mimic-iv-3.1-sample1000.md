# MedTrace 0.1.0 — MIMIC-IV 3.1 validation (aggregate results)

Run on 2026-12-10 by the maintainer on credentialed MIMIC-IV 3.1 (PhysioNet), on the maintainer's own server, with
`medtrace==0.1.0` from PyPI and `validation/validate_mimic_demo.py` (commit 9a03057):

```
--max-subjects 1000 --seed 20260101 --per-category 100 --dataset-label "MIMIC-IV 3.1"
```

Only aggregate numbers are published. No row-level data, identifiers or values leave the server
(PhysioNet credentialed data use agreement).

## A. Data compatibility (random sample of 1,000 patients with a hospital admission)

| metric | value |
|---|---|
| lab rows | 607,900 |
| patients with lab rows / sampled | 988 / 1,000 |
| admissions | 1,954 |
| distinct itemids | 763 |
| rows with a numeric value | 86.6 % |
| rows whose unit MedTrace parses | 74.9 % |
| rows with `storetime` (report time) | 98.4 % |
| rows without `hadm_id` (outpatient) | 45.7 % |
| rows whose concept is in the 0.1.0 registry | 47.5 % (35 concepts registered, 676 not) |
| rows fully usable for verification | 47.1 % |
| measurement → report time, median / p90 | 73 min / 315 min |
| `storetime` before `charttime` | 0 rows |

Most frequent concepts **not** in the 0.1.0 registry: MCH, MCHC, MCV, RDW, RDW-SD, serum indices (H, I, L), PT, PTT,
ALT, AST, estimated GFR, lymphocyte and neutrophil percentages. Units not parsed: pg, fL, #/hpf, #/lpf,
mL/min/1.73m2, mg/mg, mg/g, mOsm/kg, mm/hr. Claims about these are reported as INSUFFICIENT_EVIDENCE or
NOT_VERIFIABLE, never SUPPORTED — they reduce coverage, not safety.

## B. Error injection with independent reference labels

Claims built from real lab rows of 18 common blood tests; expected statuses decided by a reference written for this
script (it does not call MedTrace's matching, unit or temporal code).

| metric | value |
|---|---|
| cases | 1,000 (100 per category) |
| accuracy | 1.000 |
| macro-F1 | 1.000 |
| false support | 0 / 800 |
| contradiction detection recall | 1.000 |
| eligible reference groups | 241,709 |

Categories: correct, numeric error, unit conversion, unit error, temporal leakage, future reference, patient
mismatch, wrong patient record, no evidence, unsupported claim — each 100/100.

**What this shows:** on real EHR structure (duplicates, unit spellings, report-time gaps, outpatient rows) the rules
behave as documented for these 18 tests. **What it does not show:** clinical accuracy, coverage of other tests, or
performance on real AI-generated text.

## C. Performance

| step | value |
|---|---|
| reading and filtering 158 M labevents rows (validation script, not MedTrace) | 1,318 s |
| `Auditor.index` on 607,900 records | 138 s |
| verification | 189 ms per claim |
| peak Python allocation / max RSS | 1.99 GB / 4.13 GB |

Verification time per claim grows with the size of the index (≈1 ms on the 1,000-case synthetic benchmark). For
large record sets, index one patient (or admission) at a time; a faster per-patient lookup is planned.
