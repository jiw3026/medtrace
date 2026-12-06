# Mapping your data

MedTrace does not ship dataset-specific adapters in v0.1.0. Instead you convert or rename your columns to the
[common schema](schema.md). This keeps MedTrace independent of any dataset and its access conditions.
**Do not publish restricted data (MIMIC, eICU, institutional EHR extracts) in issues, tests or reports.**

## Column renaming

```python
from medtrace import load_evidence
evidence = load_evidence("my_labs.csv", field_map={
    "pid": "patient_id", "visit": "encounter_id", "test_name": "concept",
    "result": "value", "uom": "unit", "collected": "measured_at", "verified": "available_at",
})
```

CLI: `--map pid=patient_id --map test_name=concept ...`

## MIMIC-IV style lab extracts

`MIMIC_IV_LABEVENTS_FIELD_MAP` (CLI `--preset mimic-iv-labevents`) maps
`labevent_id, subject_id, hadm_id, label, itemid, valuenum, valueuom, charttime, storetime` to the schema.
You need `label` from `d_labitems` (join on `itemid`) **or** register itemids as codes. MIMIC timestamps
have no offset, so pass `assume_timezone="UTC"` (MIMIC times are date-shifted; any fixed zone works as long
as `as_of` uses the same convention).

```python
from medtrace import Auditor, ConceptRegistry, load_evidence, MIMIC_IV_LABEVENTS_FIELD_MAP

reg = ConceptRegistry()
reg.add_alias("potassium", codes=["50971"])      # itemid -> concept (verify the ids for your extract)
reg.add_alias("creatinine", codes=["50912"])
ev = load_evidence("labevents_subset.csv", field_map=MIMIC_IV_LABEVENTS_FIELD_MAP)
report = Auditor(registry=reg, assume_timezone="UTC").verify(
    claims, ev, patient_id=10001, encounter_id=20001, as_of="2180-01-01T12:00:00Z")
```

The itemids above are examples; check them against `d_labitems` of your MIMIC version, because a wrong
code mapping produces wrong matches.

## eICU style offsets

eICU stores times as minute offsets from unit admission. Convert them to absolute timestamps first, e.g.
`measured_at = admit_time + timedelta(minutes=labresultoffset)` with an arbitrary fixed `admit_time`
(and use the same reference for `as_of`).

## pandas

DataFrames can be passed directly: `auditor.verify(claims_df, labs_df, ...)`. `NaN`/`NaT` are treated as
missing.
