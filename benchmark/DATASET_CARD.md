---
license: cc-by-4.0
language:
- en
pretty_name: MedTrace-Bench
size_categories:
- 1K<n<10K
task_categories:
- text-classification
tags:
- medical
- clinical
- hallucination
- fact-verification
- ehr
- synthetic
configs:
- config_name: default
  data_files: medtrace_bench_v0.1.jsonl
---

# MedTrace-Bench v0.1

A synthetic benchmark for **verifying AI-generated clinical statements against structured patient records**.
Each case contains a small set of lab records, one claim (as an AI system might produce it), the time at which the
claim was made (`as_of`) and the expected verification status. You can use it to evaluate any verifier
(rule-based, LLM-as-judge, or retrieval-based); you do not need MedTrace.

**All data are synthetic. No real patient data are included.**

## Format (JSON Lines, one case per line)

```json
{
  "case_id": "MT-0001",
  "category": "temporal_error",
  "subcategory": "result_not_yet_available",
  "patient_id": "P12345",
  "encounter_id": null,
  "as_of": "2026-03-04T07:00:00Z",
  "clinical_records": [{"record_id": "r1", "patient_id": "P12345", "encounter_id": "E123", "concept": "potassium",
                        "value": "4.1", "unit": "mmol/L", "measured_at": "...", "available_at": "..."}],
  "claim": {"concept": "potassium", "value": "5.6", "unit": "mmol/L"},
  "expected_status": "CONTRADICTED",
  "rationale": "claimed value was measured before as_of but reported 2 h after as_of",
  "synthetic": true,
  "label_source": "construction"
}
```

Claims use the [MedTrace claim schema](https://github.com/jiw3026/medtrace/blob/main/docs/schema.md); text claims
(`kind: "text"`) are short English sentences. Values are strings so that reported precision is preserved.

## Composition (1,000 cases)

| category | n | subcategories | expected status |
|---|---|---|---|
| correct | 200 | latest_exact 60, latest_converted 40, observed_at_exact 30, rounded 30, trend 20, comparator 20 | SUPPORTED |
| numeric_error | 100 | perturbed (x0.6/0.75/1.25/1.5), decimal_shift (x10) | CONTRADICTED |
| unit_error | 100 | number not converted to the stated unit | CONTRADICTED |
| temporal_error | 100 | result_not_yet_available 40, outdated_value 30, claim_after_as_of 30 | CONTRADICTED |
| identity_error | 100 | claim_names_other_patient 50, value_from_previous_admission 50 | CONTRADICTED |
| trend_error | 100 | wrong_direction 70, stable_with_excursion 30 | CONTRADICTED |
| insufficient_evidence | 100 | no_record_of_test 30, value_only_in_other_patient 25, single_point_trend 20, right_value_wrong_time 25 | INSUFFICIENT_EVIDENCE |
| conflicting_evidence | 100 | same_time_disagreement (claim matches one of two same-time records) | CONFLICTING_EVIDENCE |
| unsupported_claim | 100 | hedged_text 25, negated_text 25, missing_unit 25, unsupported_unit 25 | NOT_VERIFIABLE |

Analytes: potassium, sodium, glucose, creatinine, calcium, hemoglobin, BUN, lactate, WBC, magnesium.

## Labelling policy

Labels are fixed **by construction**: each case is generated from a recipe that determines the correct status
(e.g. "scale the latest value by 1.5" → the claim is contradicted). The generator (`build_bench.py`) does not
import or run MedTrace. `check_bench.py` re-derives the key fact behind every label from the records (also
without MedTrace). Policy:

* The reference value is the latest record of the target patient (and encounter, if given) **available** at
  `as_of` (`available_at ≤ as_of`), unless the claim names a time (`observed_at`).
* A claim matches if it equals the record after rounding to the claim's stated decimals; converted claims use
  standard clinical SI factors. Errors are injected far outside rounding (≥ 5 % and several units of the last
  decimal) so that labels do not depend on tolerance details.
* Using information not available at `as_of`, claiming a time after `as_of`, naming another patient, or using a
  value from another admission when the verification is restricted to the current one → CONTRADICTED.
* No usable record for the claim (including values that exist only in another patient's chart, a single time point
  for a trend, or no record at the claimed time) → INSUFFICIENT_EVIDENCE. **Absence of evidence is never
  labelled CONTRADICTED.**
* Same-time records that disagree, with the claim matching only one → CONFLICTING_EVIDENCE.
* Hedged or negated text, a missing unit for a unit-bearing test, or a unit not meaningful for the test →
  NOT_VERIFIABLE.

## Metrics

`evaluate.py` reports accuracy, macro-F1, per-class precision/recall/F1, the confusion matrix, **False Support
Rate** (share of cases whose expected status is not SUPPORTED that a verifier returns as SUPPORTED — the most
important number for safety), error detection recall, verification coverage, time and peak memory.

## Reproduction

```bash
python benchmark/build_bench.py --seed 20260301     # regenerates the file byte-for-byte
python benchmark/check_bench.py                     # label invariants (no MedTrace)
python benchmark/evaluate.py                        # MedTrace results -> benchmark/results/
```

## Limitations — read before citing numbers

* **The labelling policy mirrors MedTrace's documented rules** (it was written by the same project). A perfect
  score therefore shows that MedTrace implements its documented rules consistently; it does **not** show that
  those rules are the right clinical semantics for your use case, nor that MedTrace generalises to real records.
  Use the real-data validation (`validation/validate_mimic_demo.py`) and your own spot checks for that.
* Cases are synthetic, short (1–4 records) and single-analyte; there are no free-text notes, no specimens other
  than blood, and no borderline-tolerance cases. Hard and ambiguous cases are planned for later versions.
* During construction, disagreement between MedTrace and the generator exposed one generator bug (an "outdated
  value" case whose latest value equalled the oldest one); it was fixed and an invariant was added.

## License and citation

CC BY 4.0 (data) / Apache-2.0 (code). Please cite the MedTrace repository: https://github.com/jiw3026/medtrace
