# Validation cases

Each row is a clinical scenario with the status a careful human reviewer would expect, and the status MedTrace actually returned. Answer time (`as_of`) is 2026-01-01 12:00 UTC unless noted. Regenerate with `python scripts/validation_cases.py --write`; the script exits 1 on any mismatch.

| # | Scenario | Claim | Expected | Actual | | Deciding rule |
|---|---|---|---|---|---|---|
| 1 | Latest potassium matches (flag: AVAILABILITY_ASSUMED) | K 5.8 mmol/L | `SUPPORTED` | `SUPPORTED` | OK | `numeric.compare` |
| 2 | Claim repeats an outdated value (flag: AVAILABILITY_ASSUMED) | K 4.1 mmol/L | `CONTRADICTED` | `CONTRADICTED` | OK | `numeric.compare` |
| 3 | Glucose in another unit (flag: AVAILABILITY_ASSUMED) | glucose 5.5 mmol/L | `SUPPORTED` | `SUPPORTED` | OK | `numeric.compare` |
| 4 | Creatinine in umol/L (flag: AVAILABILITY_ASSUMED) | Cr 141 umol/L | `SUPPORTED` | `SUPPORTED` | OK | `numeric.compare` |
| 5 | Calcium mEq/L vs mmol/L (valence 2) (flag: AVAILABILITY_ASSUMED) | Ca 5.0 mEq/L | `SUPPORTED` | `SUPPORTED` | OK | `numeric.compare` |
| 6 | Rounded claim (flag: AVAILABILITY_ASSUMED) | K 5.8 (record 5.83) | `SUPPORTED` | `SUPPORTED` | OK | `numeric.compare` |
| 7 | Claim rounds differently (flag: AVAILABILITY_ASSUMED) | K 5.8 (record 5.86) | `CONTRADICTED` | `CONTRADICTED` | OK | `numeric.compare` |
| 8 | Value only in another patient's chart | K 3.2 mmol/L | `INSUFFICIENT_EVIDENCE` | `INSUFFICIENT_EVIDENCE` | OK | `evidence.availability` |
| 9 | Value from a previous admission (flag: AVAILABILITY_ASSUMED) | Hb 13.5 g/dL (current admission E1) | `CONTRADICTED` | `CONTRADICTED` | OK | `numeric.compare` |
| 10 | Result reported after the answer time | lactate 2.4 (drawn 11:30, reported 12:20) | `CONTRADICTED` | `CONTRADICTED` | OK | `temporal.future_information` |
| 11 | Availability time missing (default policy) (flag: AVAILABILITY_ASSUMED) | K 5.8 (measured 09:00, availability unknown, as_of 10:00) | `SUPPORTED` | `SUPPORTED` | OK | `numeric.compare` |
| 12 | Availability time missing (strict policy) | same, availability_policy='strict' | `INSUFFICIENT_EVIDENCE` | `INSUFFICIENT_EVIDENCE` | OK | `evidence.unusable_record` |
| 13 | Result reported exactly at the answer time | lactate 2.4 (reported 12:00) | `SUPPORTED` | `SUPPORTED` | OK | `numeric.compare` |
| 14 | Right value, wrong time | K 5.8 at 05:00 (measured 08:00) | `INSUFFICIENT_EVIDENCE` | `INSUFFICIENT_EVIDENCE` | OK | `evidence.availability` |
| 15 | No record for the test | albumin 3.5 g/dL | `INSUFFICIENT_EVIDENCE` | `INSUFFICIENT_EVIDENCE` | OK | `evidence.availability` |
| 16 | Troponin I claim, only troponin T recorded | TnI 15 ng/L | `INSUFFICIENT_EVIDENCE` | `INSUFFICIENT_EVIDENCE` | OK | `evidence.availability` |
| 17 | Lab and point-of-care disagree (flag: AVAILABILITY_ASSUMED) | Na 138 (lab 138, POC 141 same time) | `CONFLICTING_EVIDENCE` | `CONFLICTING_EVIDENCE` | OK | `conflict.same_time` |
| 18 | Newest result has a unit typo (flag: AVAILABILITY_ASSUMED) | K 4.0 (newer K 6.5 'mEq') | `INSUFFICIENT_EVIDENCE` | `INSUFFICIENT_EVIDENCE` | OK | `evidence.unusable_record` |
| 19 | Claim unit not supported by the potassium concept definition | K 5.8 U/L | `NOT_VERIFIABLE` | `NOT_VERIFIABLE` | OK | `unit.incompatible` |
| 20 | Potassium in mass units (39.098 g/mol) (flag: AVAILABILITY_ASSUMED) | K 22.7 mg/dL (record 5.8 mmol/L) | `SUPPORTED` | `SUPPORTED` | OK | `numeric.compare` |
| 21 | Unit slip: mmol/L value written as mg/dL (flag: AVAILABILITY_ASSUMED) | K 5.8 mg/dL (record 5.8 mmol/L) | `CONTRADICTED` | `CONTRADICTED` | OK | `numeric.compare` |
| 22 | Claim without unit | K 5.8 | `NOT_VERIFIABLE` | `NOT_VERIFIABLE` | OK | `unit.missing` |
| 23 | Rising creatinine (flag: AVAILABILITY_ASSUMED) | creatinine increasing | `SUPPORTED` | `SUPPORTED` | OK | `trend.direction` |
| 24 | Change within reporting precision (flag: AVAILABILITY_ASSUMED) | creatinine increasing (1.0 -> 1.04) | `INSUFFICIENT_EVIDENCE` | `INSUFFICIENT_EVIDENCE` | OK | `trend.ambiguous` |
| 25 | Only one measurement (flag: AVAILABILITY_ASSUMED) | creatinine increasing | `INSUFFICIENT_EVIDENCE` | `INSUFFICIENT_EVIDENCE` | OK | `trend.points` |
| 26 | 'Stable' with a large swing (flag: AVAILABILITY_ASSUMED) | K stable within 0.5 (4.0 -> 7.0 -> 4.0) | `CONTRADICTED` | `CONTRADICTED` | OK | `trend.range` |
| 27 | Rise visible only after the answer time (flag: AVAILABILITY_ASSUMED) | creatinine increasing (rise at 14:00) | `CONTRADICTED` | `CONTRADICTED` | OK | `temporal.future_information` |
| 28 | Hedged free text | 'Potassium might be high' | `NOT_VERIFIABLE` | `NOT_VERIFIABLE` | OK | `parse.text` |
| 29 | Negated free text | 'Potassium is not 5.8 mmol/L' | `NOT_VERIFIABLE` | `NOT_VERIFIABLE` | OK | `parse.text` |
| 30 | Simple free text (flag: AVAILABILITY_ASSUMED) | 'Potassium is 5.8 mmol/L' | `SUPPORTED` | `SUPPORTED` | OK | `numeric.compare` |

30/30 cases match.
