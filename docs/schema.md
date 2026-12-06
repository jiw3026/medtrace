# Common schema

MedTrace verifies **structured claims** against **structured evidence records**. Convert your data to the
fields below (or rename columns with `field_map` / `--map`). Unknown fields are kept as `metadata` and shown in
provenance.

## Evidence record (`EvidenceRecord`)

| field | type | required | description |
|---|---|---|---|
| `record_id` | str/int | recommended | unique id; `row-N` is generated if missing (and reported as a data issue) |
| `patient_id` | str/int | **yes** | compared as a trimmed string; `12345.0` → `12345` |
| `encounter_id` | str/int | optional | admission / ICU stay / visit |
| `concept` | str | yes (or `code`) | name or alias of a registered concept, otherwise a `custom:` concept |
| `code` | str/int | optional | external code; takes precedence over `concept` if registered |
| `value` | number or numeric string | **yes** | `5.8`, `"5.80"`, `"1.2e3"`. Rejected: `"<0.01"`, `"1,200"`, `"5.8 mmol/L"`, booleans, NaN, ±Infinity |
| `unit` | str | yes* | see `medtrace.units.known_units()`; *not needed for unit-less concepts |
| `measured_at` | ISO 8601 | yes for time-based checks | collection / charting time, e.g. `2026-01-01T08:00:00Z`, `2026-01-01 17:00:00+09:00` |
| `available_at` | ISO 8601 | optional | when the result became available (lab store/verify time); defaults to `measured_at`; if earlier than `measured_at` it is raised to `measured_at` and reported |
| `source` | str | optional | e.g. `lab`, `poc`, `vitals`, file name |
| `metadata` | dict | optional | anything else |

### Timestamps

* ISO 8601 date **and** time: `YYYY-MM-DD[T ]HH:MM[:SS[.fraction]]` plus offset `Z`, `±HH:MM`, `±HHMM` or `±HH`.
* Naive timestamps (no offset) are rejected unless `assume_timezone` is given. This is deliberate: silent
  local-time assumptions are a common source of look-ahead bugs.
* Date-only values and numeric epochs are rejected as ambiguous.
* All times are normalised to UTC; reports show UTC (`...Z`).

## Claim (`Claim`)

| field | applies to | description |
|---|---|---|
| `claim_id` | all | generated (`claim-N`) if missing |
| `kind` | all | `value` (default), `trend`, `text` (`type` is accepted as an alias in files) |
| `concept` / `code` | value, trend | what the claim is about |
| `value` | value | number or numeric string (string keeps trailing zeros → precision) |
| `unit` | value, trend | required for value claims unless the concept is unit-less; for trends only with `threshold` |
| `comparator` | value | `=` (default), `>`, `>=`, `<`, `<=`, `above`, `below`, `≥`, `≤` |
| `observed_at` | value | the claim refers to the record measured at this time (± `observed_at_tolerance_minutes`) |
| `window_start`, `window_end` | value, trend | inclusive window; `window_end` defaults to `as_of` |
| `selector` | value | `latest` (default), `any`, `all` (with a window) |
| `direction` | trend | `increasing`/`decreasing`/`stable` (aliases: rising, rose, fell, unchanged …) |
| `threshold` | trend | minimum change (in `unit`) to count as increase/decrease; required for `stable` |
| `trend_method` | trend | `endpoints` (default) or `monotonic` |
| `tolerance_abs`, `tolerance_rel` | value | explicit tolerance (claim unit / fraction of record value) |
| `patient_id`, `encounter_id` | all | optional; must agree with `verify(patient_id=..., encounter_id=...)` |
| `text` | all | original sentence (for reports) or input for `kind="text"` |
| `metadata` | all | anything else |

Empty strings (e.g. blank CSV cells) mean "not provided".

## File formats

* **JSON**: an array of objects, or `{"claims": [...]}` / `{"evidence": [...]}` / `{"records": [...]}`.
  `NaN`/`Infinity` literals are rejected.
* **JSON Lines** (`.jsonl`, `.ndjson`): one object per line, blank lines ignored.
* **CSV / TSV**: UTF-8 (BOM allowed), header row required, consistent column count.
