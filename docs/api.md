# Python API

```python
from medtrace import (Auditor, Claim, EvidenceRecord, Status, Report, VerificationResult,
                      ConceptRegistry, Concept, load_claims, load_evidence, load_example,
                      parse_claim_text, MIMIC_IV_LABEVENTS_FIELD_MAP, InputError)
```

## `Auditor`

```python
Auditor(
    registry=None,                     # ConceptRegistry; default: built-in concepts
    assume_timezone=None,              # "UTC", "+09:00", "Asia/Seoul"; None rejects naive timestamps
    precision="reported",              # or "exact"
    observed_at_tolerance_minutes=0,   # how far measured_at may be from a claim's observed_at
    future_match_policy="contradict",  # or "insufficient"
    allow_undated=False,               # allow records without measured_at for selector any/all
    availability_policy="assume",      # or "strict": never assume a missing available_at
    max_listed_ids=20,                 # record ids listed per exclusion reason / flag
    include_metadata=False,            # copy extra input columns into provenance (privacy: off by default)
)
```

### `Auditor.verify(claims, evidence, patient_id=None, encounter_id=None, as_of=None) -> Report`

* `claims` – a list of `Claim`, dicts, or strings (strings are treated as `kind="text"`); a single claim or a
  pandas DataFrame also works.
* `evidence` – a list of `EvidenceRecord` / dicts, a pandas DataFrame, `{"evidence": [...]}`, or an
  `EvidenceIndex` from `Auditor.index()`.
* `patient_id` – the patient the claims are about. If omitted, each claim must carry its own `patient_id`
  (batch mode in one report).
* `encounter_id` – optional admission/stay restriction.
* `as_of` – the time at which the AI produced its answer. Records measured or made available later are
  excluded. Must include a UTC offset unless `assume_timezone` is set. If omitted, look-ahead checks are
  disabled and a warning is recorded in `report.metadata["warnings"]`.

Malformed individual claims/records never raise; they become `NOT_VERIFIABLE` results or data issues.
Claim fields with the wrong type (e.g. `comparator=False`, `concept=["K"]`) are `NOT_VERIFIABLE`
(`claim.schema`), never coerced. NaN / `pd.NA` / `NaT` mean "not provided". `ValueError` is raised only for
invalid argument values (e.g. an unparseable `as_of`); `TypeError` for arguments of the wrong type
(e.g. `evidence` given as a string/path — use `load_evidence` — or `patient_id` given as a list).

### `Auditor.index(evidence) -> EvidenceIndex`

Validate and index evidence once, then reuse it: `auditor.verify(claims, idx, ...)`.

### `Auditor.verify_batch(jobs, evidence=None) -> list[Report]`

`jobs` is an iterable of dicts with `claims` and optionally `evidence`, `patient_id`, `encounter_id`,
`as_of`. A shared `evidence` is indexed once.

## `Report`

| member | description |
|---|---|
| `report.results` / iteration / `len()` | `VerificationResult` objects in claim order |
| `report[0]`, `report["claim-id"]` | access by position or claim id |
| `report.counts()` | `{status: n}` for all five statuses |
| `report.by_status("CONTRADICTED")` | filter |
| `report.all_supported` | `True` if non-empty and every claim is `SUPPORTED` |
| `report.metadata` | version, generated_at, patient, encounter, as_of, settings, warnings |
| `report.data_issues` | `{"counts": {...}, "items": [{"record_id", "issue"}], "truncated"}` (no values) |
| `report.summary(print_output=True)` | plain-text summary (returned as a string) |
| `report.to_dict()` | JSON-compatible dict |
| `report.to_json(path=None)` | strict JSON (no NaN/Infinity); returns the text |
| `report.to_html(path=None)` | self-contained, escaped HTML |
| `report.to_csv(path=None)` | one row per claim |

## `VerificationResult`

| attribute | description |
|---|---|
| `claim_id` | claim id |
| `status` | `Status` enum (`.value` is the string) |
| `rule` | id of the rule that decided the status (see [rules.md](rules.md)) |
| `reason` | human-readable explanation |
| `claim` | the claim as verified (after text parsing / normalisation) |
| `checks` | list of `{"rule", "outcome", "message"}` in evaluation order; outcomes `pass`, `fail`, `warn`, `info` |
| `rules_applied` | unique rule ids from `checks` |
| `evidence_used` | provenance of the deciding records incl. `compared_value` / `compared_unit` |
| `excluded` | `{reason: {"count", "record_ids"}}` |
| `flags` | diagnostic flags |
| `details` | rule-specific details (window, selector, trend series, matching ids …) |

## Loading files

```python
claims = load_claims("claims.json")                  # .json, .jsonl/.ndjson, .csv, .tsv
evidence = load_evidence("labs.csv", field_map={"subject_id": "patient_id", "charttime": "measured_at"})
```

Both raise `InputError` with file name and line/column for unreadable or structurally invalid files
(invalid JSON, `NaN` literals, duplicate JSON keys, excessive nesting, ragged CSV rows, duplicate or empty
headers, column names that only nearly match the schema such as `Available_At`, non-UTF-8, unknown extension …).
CSV/TSV values are kept as strings; empty cells mean "not provided"; quoted multi-line cells are supported.
With `field_map`, a mapped column always wins; an unmapped column with the same name as a mapping target is kept
as `source_<name>` (e.g. MIMIC's text `value` becomes `source_value` when `valuenum` is mapped to `value`).

## Concepts

```python
reg = ConceptRegistry()                         # built-ins
reg.lookup("K")                                 # Concept(id="potassium", ...)
reg.add_alias("potassium", "K+", codes=["50971"])
reg.register(Concept(id, display, dimensions, canonical_unit, aliases=(), codes=(),
                     molar_mass=None, valence=None, unitless=False))
```

Dimensions: `mass_concentration`, `molar_concentration`, `equivalent_concentration`, `number_concentration`,
`activity_concentration`, `fraction`, `dimensionless`, `pressure`, `frequency`, `temperature`, `mass`,
`length`, `time`, `volume`, `volume_rate`, `molar_ratio`. `medtrace.units.known_units()` lists all unit symbols.

## Text parsing

`parse_claim_text(sentence, registry=None) -> (Claim | None, reason)` parses one sentence;
`split_sentences(text)` splits a paragraph without breaking decimals.
