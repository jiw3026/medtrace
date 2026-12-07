# Command line

```
medtrace --version
medtrace example [--out DIR] [--run]
medtrace verify CLAIMS EVIDENCE [options]
medtrace concepts
medtrace parse "TEXT"
python -m medtrace ...           # equivalent
```

## `medtrace verify`

| option | description |
|---|---|
| `CLAIMS`, `EVIDENCE` | `.json`, `.jsonl`/`.ndjson`, `.csv`, `.tsv` files |
| `--patient-id ID` | target patient (omit to use each claim's `patient_id`) |
| `--encounter-id ID` | restrict to one encounter/admission |
| `--as-of TIME` | ISO 8601 with offset, e.g. `2026-01-01T12:00:00Z` |
| `--assume-timezone TZ` | timezone for naive timestamps: `UTC`, `+09:00`, `Asia/Seoul` |
| `--precision {reported,exact}` | numeric matching mode (default `reported`) |
| `--observed-at-tolerance MIN` | tolerance for `observed_at` claims (default 0) |
| `--future-match {contradict,insufficient}` | status when a claim matches only not-yet-available records |
| `--availability-policy {assume,strict}` | records without `available_at`: assume available at `measured_at` (flagged) or never use |
| `--map SOURCE=FIELD` | rename an evidence column (repeatable) |
| `--preset mimic-iv-labevents` | built-in column mapping |
| `--json PATH`, `--html PATH`, `--csv PATH` | write reports |
| `--fail-on STATUS` | exit 1 if any claim has STATUS (repeatable) |
| `--claims-format`, `--evidence-format` | `json`, `jsonl`, `csv`, `tsv` when the extension does not tell (e.g. `.txt`) |
| `--include-metadata` | copy extra input columns into report provenance (off by default) |
| `-q`, `--quiet` | do not print the summary; warnings still go to stderr |

Exit codes: `0` success, `1` a `--fail-on` status occurred **or** `--fail-on` was given but there were no claims
or no evidence records, `2` input/usage/file error (one-line message on stderr), `3` unexpected internal error.
A traceback is never printed for bad input.

Example:

```bash
medtrace example --out demo
medtrace verify demo/example_claims.json demo/example_evidence.csv \
  --patient-id P001 --encounter-id E1 --as-of 2026-01-01T12:00:00Z \
  --json demo/report.json --html demo/report.html --fail-on CONTRADICTED
```

## `medtrace parse`

Shows how the limited text parser interprets each sentence (one JSON object per sentence):

```bash
$ medtrace parse "Potassium is 5.8 mmol/L. Potassium might be high"
{"text": "Potassium is 5.8 mmol/L", "parsed": true, "claim": {...}}
{"text": "Potassium might be high", "parsed": false, "reason": "sentence does not match a supported pattern"}
```
