# Rules, statuses and decision order

Every claim passes through the same pipeline. Each step adds a check (`rule`, `outcome`, `message`) to
`result.checks`; `result.rule` names the rule that decided the status.

## Decision order

1. **Claim interpretation** – invalid kind, missing concept/value, unknown/incompatible/missing unit,
   invalid times, unsupported selector, unparseable text → `NOT_VERIFIABLE`.
2. **Identity** – claim names a patient/encounter different from the target → `CONTRADICTED`
   (`identity.patient`, `identity.encounter`). No patient known → `NOT_VERIFIABLE`.
3. **Temporal claim check** – claim's `observed_at` or `window_start` after `as_of` → `CONTRADICTED`
   (`temporal.claim_after_as_of`). A `window_end` after `as_of` is clipped (flag `WINDOW_CLIPPED_TO_AS_OF`).
4. **Evidence gathering** – only records of the target patient, the same concept (and encounter if given),
   with a valid numeric value, a convertible unit, a valid timestamp, measured **and** available at or before
   `as_of`, and inside the window. Everything else is listed in `result.excluded` by reason.
5. **No usable evidence** → `INSUFFICIENT_EVIDENCE` (`evidence.availability`) — except when the claim
   matches records that were not yet available at `as_of` and `future_match_policy="contradict"`
   → `CONTRADICTED` (`temporal.future_information`).
6. **Deciding records** – `latest` (default): the most recent time point; `at`: records at `observed_at`
   (± tolerance); `any`/`all`: every time point in the window. Records at the same time point that disagree
   *about the claim* (some match, some do not) → `CONFLICTING_EVIDENCE` (`conflict.same_time`).
7. **Comparison** → `SUPPORTED` or `CONTRADICTED` (`numeric.compare`, `trend.direction`, `trend.monotonic`).
   Trends with fewer than two time points → `INSUFFICIENT_EVIDENCE` (`trend.points`); a change within
   reporting precision → `INSUFFICIENT_EVIDENCE` (`trend.ambiguous`).

**Absence of evidence never produces `CONTRADICTED`.**

## Numeric matching

* `precision="reported"` (default): `|claim − record| ≤ ½·10^(−d)` where *d* is the number of decimals written
  in the claim (`5.8` → ±0.05, `140` → ±0.5, `"5.80"` → ±0.005). When a unit conversion was needed, the
  record's own rounding (propagated through the conversion) is added. A tiny relative epsilon (1e-9)
  absorbs floating-point noise.
* `precision="exact"`: epsilon only.
* `tolerance_abs` / `tolerance_rel` on a claim override both (in the claim's unit).
* Comparators `>`, `>=`, `<`, `<=` (also `above`, `below`) compare the record value with the claim value.
* Records at the same time are *consistent* if they are equal (same unit) or equal within their combined
  reporting precision (different units).

## Trend matching

* Window: `window_start`..`window_end` (inclusive); default end is `as_of`.
* `endpoints` (default): compares the mean of the first and the last time point. `monotonic`: additionally
  every consecutive step must not reverse beyond the noise band.
* Without a threshold, a change larger than the combined reporting precision of the two endpoints counts as
  increasing/decreasing; identical endpoints contradict an increase/decrease claim.
* With `threshold` (requires `unit` unless the concept is unit-less): change > threshold → increasing,
  < −threshold → decreasing, otherwise stable. `stable` claims require a threshold.

## Flags

| flag | meaning |
|---|---|
| `OUTDATED_VALUE_MATCH` | claim matches an older record, not the latest |
| `FUTURE_LEAKAGE_SUSPECTED` | claim (or claimed trend) matches records not available at `as_of` |
| `FUTURE_REFERENCE` | claim refers to a time after `as_of` |
| `POSSIBLE_PATIENT_MIXUP` | claim value matches another patient's record |
| `POSSIBLE_ENCOUNTER_MIXUP` | claim value matches a record from another encounter |
| `VALUE_MATCHES_OTHER_TIME` | value matches this patient's record at a different time |
| `PATIENT_ID_MISMATCH`, `ENCOUNTER_ID_MISMATCH` | claim names another patient/encounter |
| `CONFLICTING_RECORDS` | same-time records disagree (may or may not change the verdict) |
| `NON_MONOTONIC` | series reverses direction inside the window |
| `CLAIM_MORE_PRECISE_THAN_RECORD` | claim states more decimals than the record supports |
| `UNIT_MISSING`, `UNIT_UNKNOWN`, `UNIT_INCOMPATIBLE` | claim unit problems |
| `UNREGISTERED_CONCEPT` | claim concept is not in the registry (exact-name matching only) |
| `WINDOW_CLIPPED_TO_AS_OF` | claim window extended past `as_of` |
| `PARSED_FROM_TEXT` | claim was produced by the text parser |

## Exclusion reasons (`result.excluded`)

`duplicate_record`, `missing_value`, `non_numeric_value`, `non_finite_value`, `unit_missing`, `unit_unknown`,
`unit_incompatible`, `other_encounter`, `encounter_unknown`, `invalid_timestamp`, `undated`,
`measured_after_as_of`, `not_yet_available_at_as_of`, `availability_unknown`, `outside_window`.

## Data issues (`report.data_issues`)

Per-record problems found while indexing (ids and codes only): `missing_record_id`, `missing_patient_id`,
`missing_concept`, `missing_value`, `non_numeric_value`, `non_finite_value`, `unit_missing`, `unit_unknown`,
`measured_at_<code>`, `available_at_<code>`, `available_before_measured`, `duplicate_record`,
`duplicate_record_id`, `invalid_record_type`.
