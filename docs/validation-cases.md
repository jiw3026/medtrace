# Validation cases

Each row is a clinical scenario with the status a careful human reviewer would expect, and the status MedTrace actually returned. Answer time (`as_of`) is 2026-01-01 12:00 UTC unless noted. Regenerate with `python scripts/validation_cases.py --write`; the script exits 1 on any mismatch.

| # | Scenario | Claim | Expected | Actual | | Deciding rule |
|---|---|---|---|---|---|---|
| 1 | Latest potassium matches | K 5.8 mmol/L | `SUPPORTED` | `SUPPORTED` | OK | `numeric.compare` |
| 2 | Claim repeats an outdated value | K 4.1 mmol/L | `CONTRADICTED` | `CONTRADICTED` | OK | `numeric.compare` |
| 3 | Glucose in another unit | glucose 5.5 mmol/L | `SUPPORTED` | `SUPPORTED` | OK | `numeric.compare` |
| 4 | Creatinine in umol/L | Cr 141 umol/L | `SUPPORTED` | `SUPPORTED` | OK | `numeric.compare` |
| 5 | Calcium mEq/L vs mmol/L (valence 2) | Ca 5.0 mEq/L | `SUPPORTED` | `SUPPORTED` | OK | `numeric.compare` |
| 6 | Rounded claim | K 5.8 (record 5.83) | `SUPPORTED` | `SUPPORTED` | OK | `numeric.compare` |
| 7 | Claim rounds differently | K 5.8 (record 5.86) | `CONTRADICTED` | `CONTRADICTED` | OK | `numeric.compare` |
| 8 | Value only in another patient's chart | K 3.2 mmol/L | `INSUFFICIENT_EVIDENCE` | `INSUFFICIENT_EVIDENCE` | OK | `evidence.availability` |
| 9 | Value from a previous admission | Hb 13.5 g/dL (current admission E1) | `CONTRADICTED` | `CONTRADICTED` | OK | `numeric.compare` |
| 10 | Result reported after the answer time | lactate 2.4 (drawn 11:30, reported 12:20) | `CONTRADICTED` | `CONTRADICTED` | OK | `temporal.future_information` |
| 11 | Result reported exactly at the answer time | lactate 2.4 (reported 12:00) | `SUPPORTED` | `SUPPORTED` | OK | `numeric.compare` |
| 12 | Right value, wrong time | K 5.8 at 05:00 (measured 08:00) | `INSUFFICIENT_EVIDENCE` | `INSUFFICIENT_EVIDENCE` | OK | `evidence.availability` |
| 13 | No record for the test | albumin 3.5 g/dL | `INSUFFICIENT_EVIDENCE` | `INSUFFICIENT_EVIDENCE` | OK | `evidence.availability` |
| 14 | Troponin I claim, only troponin T recorded | TnI 15 ng/L | `INSUFFICIENT_EVIDENCE` | `INSUFFICIENT_EVIDENCE` | OK | `evidence.availability` |
| 15 | Lab and point-of-care disagree | Na 138 (lab 138, POC 141 same time) | `CONFLICTING_EVIDENCE` | `CONFLICTING_EVIDENCE` | OK | `conflict.same_time` |
| 16 | Newest result has a unit typo | K 4.0 (newer K 6.5 'mEq') | `INSUFFICIENT_EVIDENCE` | `INSUFFICIENT_EVIDENCE` | OK | `evidence.unusable_record` |
| 17 | Claim unit impossible for the test | K 5.8 mg/dL | `NOT_VERIFIABLE` | `NOT_VERIFIABLE` | OK | `unit.incompatible` |
| 18 | Claim without unit | K 5.8 | `NOT_VERIFIABLE` | `NOT_VERIFIABLE` | OK | `unit.missing` |
| 19 | Rising creatinine | creatinine increasing | `SUPPORTED` | `SUPPORTED` | OK | `trend.direction` |
| 20 | Change within reporting precision | creatinine increasing (1.0 -> 1.04) | `INSUFFICIENT_EVIDENCE` | `INSUFFICIENT_EVIDENCE` | OK | `trend.ambiguous` |
| 21 | Only one measurement | creatinine increasing | `INSUFFICIENT_EVIDENCE` | `INSUFFICIENT_EVIDENCE` | OK | `trend.points` |
| 22 | 'Stable' with a large swing | K stable within 0.5 (4.0 -> 7.0 -> 4.0) | `CONTRADICTED` | `CONTRADICTED` | OK | `trend.range` |
| 23 | Rise visible only after the answer time | creatinine increasing (rise at 14:00) | `CONTRADICTED` | `CONTRADICTED` | OK | `temporal.future_information` |
| 24 | Hedged free text | 'Potassium might be high' | `NOT_VERIFIABLE` | `NOT_VERIFIABLE` | OK | `parse.text` |
| 25 | Negated free text | 'Potassium is not 5.8 mmol/L' | `NOT_VERIFIABLE` | `NOT_VERIFIABLE` | OK | `parse.text` |
| 26 | Simple free text | 'Potassium is 5.8 mmol/L' | `SUPPORTED` | `SUPPORTED` | OK | `numeric.compare` |

26/26 cases match.
