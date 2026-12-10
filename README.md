# MedTrace

**English** | [한국어](https://github.com/jiw3026/medtrace/blob/main/README.ko.md)

**Your AI says the right number. But did it read the right patient, at the right time?**

MedTrace checks what an AI says about a patient against the patient's structured records — deterministically,
without another LLM, an API key or a GPU.

*A research and developer toolkit for evaluating clinical AI outputs. It is not a clinically validated
decision-support system and not a general hallucination detector.*

**[Try it in your browser](https://huggingface.co/spaces/jiw3026/MedTrace)** (no install, synthetic data) · `pip install medtrace` · [Colab quickstart](https://colab.research.google.com/github/jiw3026/medtrace/blob/main/notebooks/01_quickstart.ipynb) · [Benchmark](https://huggingface.co/datasets/jiw3026/MedTrace-Bench) · [Report a problem](https://github.com/jiw3026/medtrace/issues/new/choose)

![python](https://img.shields.io/badge/python-3.10--3.14-blue) ![license](https://img.shields.io/badge/license-Apache--2.0-green) ![deps](https://img.shields.io/badge/dependencies-0-brightgreen) ![offline](https://img.shields.io/badge/runs-offline-lightgrey)

![MedTrace Playground: three AI statements checked against a synthetic lab record — one supported, two contradicted, with the deciding record highlighted](https://raw.githubusercontent.com/jiw3026/medtrace/main/docs/assets/playground-demo.gif)

An AI summary says **"Potassium is 8.5 mmol/L."** The chart says 5.8 mmol/L, measured at 08:00.
MedTrace returns `CONTRADICTED`, names the record it compared, and tells you why:

```text
[CONTRADICTED] c1: latest record(s) at 2026-01-01T08:00:00Z: 5.8 mmol/L does not match claim = 8.5 mmol/L
[CONTRADICTED] c2: the claim matches only record(s) that were not available at as_of 2026-01-01T12:00:00Z
               (look-ahead / future information)   flags: FUTURE_LEAKAGE_SUSPECTED
[INSUFFICIENT_EVIDENCE] c3: no usable evidence for this patient and concept (no records for this concept);
               the claim is not judged false
```

```bash
pip install medtrace
```

```python
from medtrace import Auditor, load_example

report = Auditor().verify(**load_example())   # synthetic patient; use your own records the same way
report.to_html("audit.html")
```

It catches the errors that matter when LLMs, RAG pipelines or agents read clinical data: wrong numbers, wrong or
unconverted units, values from another patient or admission, results that were not yet reported when the answer
was written (look-ahead), outdated values, wrong trend directions, and conflicting records. No GPU, no API key, no
network, no dependencies.

**Get started:** [Playground](https://huggingface.co/spaces/jiw3026/MedTrace) (in the browser, synthetic data) ·
[Colab: quickstart](https://colab.research.google.com/github/jiw3026/medtrace/blob/main/notebooks/01_quickstart.ipynb) ·
[Colab: MIMIC-IV demo](https://colab.research.google.com/github/jiw3026/medtrace/blob/main/notebooks/02_mimic_demo.ipynb) ·
[Colab: audit LLM answers](https://colab.research.google.com/github/jiw3026/medtrace/blob/main/notebooks/03_audit_llm_outputs.ipynb) ·
[Promptfoo / DeepEval examples](https://github.com/jiw3026/medtrace/blob/main/integrations/README.md) ·
[Turn free text into claims](https://github.com/jiw3026/medtrace/blob/main/recipes/claim_extraction/prompt.md) ·
[Map your own data](https://github.com/jiw3026/medtrace/blob/main/docs/mapping.md) ·
[How well it works](#how-well-does-it-work)

* **Model-agnostic.** Works on structured claims, so it sits behind any model, pipeline or evaluation framework.
* **Conservative by design.** Missing evidence is never treated as a contradiction; text it cannot parse is
  `NOT_VERIFIABLE`, never "verified"; a relevant record it cannot read blocks a verdict instead of being skipped.
* **Traceable.** Every result lists the rules applied, the deciding records (source, measured and reported
  times) and the excluded records with reasons.

> **Scope.** MedTrace verifies *consistency between AI output and the records you supply*. It does **not**
> judge clinical correctness, appropriateness of care, or patient safety, and it is not a medical device.
> A `SUPPORTED` result only means "the supplied records agree with this claim under the listed rules".

## How well does it work?

| evidence | what it shows | result |
|---|---|---|
| Test suite (Python 3.10–3.14) | the code follows [its rules](https://github.com/jiw3026/medtrace/blob/main/docs/rules.md), incl. malformed input | all pass ([release notes](https://github.com/jiw3026/medtrace/blob/main/docs/release-notes-0.1.0.md)) |
| [Mutation check](https://github.com/jiw3026/medtrace/blob/main/scripts/mutation_check.py) | 30 deliberately injected safety bugs (as_of filter removed, wrong molar mass, other patients' data used, …) are caught | 30/30 caught |
| [MedTrace-Bench](https://github.com/jiw3026/medtrace/blob/main/benchmark/DATASET_CARD.md) (1,000 synthetic cases, labels built without MedTrace) | accuracy, false support rate | 100 % / 0 % — agreement with predefined synthetic scenarios under the documented policy; **not** clinical accuracy or general hallucination-detection performance |
| [Unit constants](https://github.com/jiw3026/medtrace/blob/main/docs/units-reference.md) | molar masses / SI factors vs IUPAC atomic weights and published factors | all agree |
| [LLM audit example](https://github.com/jiw3026/medtrace/blob/main/examples/llm_audit/README.md) (20 synthetic patients, 168 extracted claims) | real LLM answers + LLM extraction | 0 false support on 102 re-checked value claims; 3 false alarms from trend claims without a window (documented) |
| [MIMIC-IV 3.1 validation](https://github.com/jiw3026/medtrace/blob/main/validation/results/mimic-iv-3.1-sample1000.md) | real EHR records, 1,000 random patients, 1,000 injected-error cases on 18 blood tests | 100 % agreement, 0 false support; but only 47 % of lab rows use concepts in the 0.1.0 registry (no MCV/MCH/RDW, PT/PTT, ALT/AST, eGFR yet) and verification takes ~0.2 s per claim on 600 k records |
| [Playground browser tests](https://github.com/jiw3026/medtrace/blob/main/tests_browser/test_playground.py) | the in-browser page runs the released wheel and agrees with CPython on every example | Chromium: all pass; **Firefox, WebKit: pending** (configured in CI) |
| [Promptfoo / DeepEval examples](https://github.com/jiw3026/medtrace/blob/main/integrations/README.md) | the assertion and metric return the expected pass/fail | DeepEval: run. Promptfoo: assertion tested directly; **CLI run pending** (configured in CI) |

*Definitions.* **False support rate** = share of cases whose expected status is not SUPPORTED but MedTrace returned
SUPPORTED. **Verification coverage** = share of claims, among those the benchmark marks as checkable from the
records, that received a status other than NOT_VERIFIABLE; it does not mean every clinical statement can be checked.
MedTrace verifies lab-style numeric values, units, timing and trends; free-text reasoning, diagnoses and
recommendations are `NOT_VERIFIABLE` by design.

---

## Installation

```bash
pip install medtrace
# optional: IANA time-zone database for Windows (only needed for --assume-timezone Asia/Seoul etc.)
pip install "medtrace[tz]"
```

Python 3.10–3.14 on Linux, macOS and Windows. The base install has **no dependencies**.

## Quickstart (30 seconds, synthetic data)

```bash
medtrace example --out demo --run      # writes synthetic data, verifies it, writes demo/report.html
```

or in Python:

```python
from medtrace import Auditor, load_example

report = Auditor().verify(**load_example())   # synthetic patient P001, as_of 2026-01-01T12:00Z
report.summary()
report.to_html("report.html")
```

## Verifying your own data

```python
from medtrace import Auditor

evidence = [  # your records, converted to MedTrace's common schema (see below)
    {"record_id": "lab-1", "patient_id": "P001", "encounter_id": "E1", "concept": "potassium",
     "value": 5.8, "unit": "mmol/L", "measured_at": "2026-01-01T08:00:00Z",
     "available_at": "2026-01-01T08:40:00Z", "source": "lab"},
    {"record_id": "lab-2", "patient_id": "P001", "encounter_id": "E1", "concept": "glucose",
     "value": 99, "unit": "mg/dL", "measured_at": "2026-01-01T07:00:00Z", "source": "lab"},
]

claims = [  # what the AI said, as structured claims
    {"claim_id": "a1", "concept": "potassium", "value": 5.8, "unit": "mEq/L"},
    {"claim_id": "a2", "concept": "glucose", "value": 5.5, "unit": "mmol/L"},
    {"claim_id": "a3", "kind": "trend", "concept": "creatinine", "direction": "increasing"},
    "Potassium is 5.8 mmol/L",          # short free text: parsed only if it matches a supported pattern
]

report = Auditor().verify(claims, evidence, patient_id="P001", encounter_id="E1",
                          as_of="2026-01-01T12:00:00Z")
report.summary()
report.to_json("report.json")
report.to_html("report.html")
report.to_csv("report.csv")

for r in report:
    print(r.claim_id, r.status.value, r.rule, r.reason)
    print("  used:", [e["record_id"] for e in r.evidence_used], "excluded:", r.excluded)
```

From the command line (JSON, JSON Lines, CSV or TSV):

```bash
medtrace verify claims.json evidence.csv --patient-id P001 --encounter-id E1 \
    --as-of 2026-01-01T12:00:00Z --json report.json --html report.html --fail-on CONTRADICTED
```

`--fail-on` makes the command exit with code 1 (also when there is nothing to verify), so MedTrace can gate a CI
pipeline or an evaluation run. Input/usage errors exit with 2, unexpected internal errors with 3.

## Statuses

| Status | Meaning |
|---|---|
| `SUPPORTED` | Usable evidence agrees with the claim. |
| `CONTRADICTED` | Usable evidence disagrees, **or** an identity / temporal rule is violated (claim names another patient, refers to a time after `as_of`, or matches only information that was not yet available). |
| `INSUFFICIENT_EVIDENCE` | No usable evidence. The claim is **not** considered false. |
| `CONFLICTING_EVIDENCE` | The deciding records disagree with each other *about this claim* (some support it, some contradict it). |
| `NOT_VERIFIABLE` | The claim is malformed, unsupported, ambiguous (e.g. no unit, "stable" without a threshold), or not comparable (incompatible unit). |

## What is verified (v0.1.0)

| Check | What MedTrace does |
|---|---|
| **Numerical** | Compares the claimed value with the deciding record(s). Default `precision="reported"`: the claim must equal the record rounded to the claim's stated decimals (`5.8` matches `5.83`, not `5.86`). Also `exact` mode, explicit `tolerance_abs`/`tolerance_rel`, and comparators `= > >= < <=`. |
| **Unit** | Parses units from an explicit table (no guessing). Converts within a dimension (g/L ↔ mg/dL) and across dimensions **only** with concept constants (glucose mg/dL ↔ mmol/L via molar mass, Ca mmol/L ↔ mEq/L via valence). Incompatible or unknown units → `NOT_VERIFIABLE`. |
| **Temporal** | Excludes records measured or *made available* after `as_of`; flags claims about times after `as_of`; `observed_at` (with optional tolerance) and `window_start`/`window_end` claims; timezone-aware throughout. |
| **Identity** | Only the target patient's (and optionally encounter's) records are used. A claim naming another patient/encounter is `CONTRADICTED`; values that only match another patient's or encounter's records are flagged (`POSSIBLE_PATIENT_MIXUP`, `POSSIBLE_ENCOUNTER_MIXUP`). |
| **Trend** | Compares the first and last time point in the window (or requires monotonicity). Reports the compared records, window, delta and series. A change within reporting precision is *ambiguous* (`INSUFFICIENT_EVIDENCE`); "stable" requires an explicit threshold; fewer than two time points is insufficient. |
| **Evidence availability** | Explains why no evidence was usable (other encounter, missing value, missing unit, undated, after as_of …). |
| **Evidence provenance** | Each result carries the deciding records (id, source, patient, encounter, raw and compared value/unit, measured/available times, metadata). |
| **Conflict detection** | Same-time records that disagree are detected; the status becomes `CONFLICTING_EVIDENCE` only when the disagreement changes the verdict for that claim. Exact duplicates are de-duplicated and reported. |

Diagnostic **flags** include `OUTDATED_VALUE_MATCH`, `FUTURE_LEAKAGE_SUSPECTED`, `POSSIBLE_PATIENT_MIXUP`,
`POSSIBLE_ENCOUNTER_MIXUP`, `VALUE_MATCHES_OTHER_TIME`, `CONFLICTING_RECORDS`, `NON_MONOTONIC`,
`CLAIM_MORE_PRECISE_THAN_RECORD`, `UNREGISTERED_CONCEPT`, `WINDOW_CLIPPED_TO_AS_OF`, `PARSED_FROM_TEXT`.
See [docs/rules.md](https://github.com/jiw3026/medtrace/blob/main/docs/rules.md) for the full rule reference and decision order.

## Common schema

**Evidence record**

| field | required | notes |
|---|---|---|
| `record_id` | recommended | generated (`row-N`) if missing |
| `patient_id` | yes | records without it are never used |
| `encounter_id` | optional | admission / stay id |
| `concept` and/or `code` | yes | concept name or alias; `code` (e.g. LOINC, local item id). `NA`/`N/A` mean missing. If claim and record both carry a code, the codes must match |
| `value` | yes | plain number (`"5.8"`, `5.8`); `"<0.01"`, `"1,200"`, text → excluded |
| `unit` | yes* | *not for unit-less concepts (pH, INR, GCS) |
| `measured_at` | yes for most checks | ISO 8601 **with offset** (`Z`, `+09:00`) unless `assume_timezone` is set |
| `available_at` | optional | result/verification time; defaults to `measured_at` |
| `source` | optional | shown in provenance |
| *any other column* | – | kept as `metadata` |

**Claim**

| field | notes |
|---|---|
| `claim_id` | generated if missing |
| `kind` | `value` (default), `trend`, or `text` |
| `concept` / `code` | what was measured |
| `value`, `unit`, `comparator` | value claims |
| `observed_at` *or* `window_start`/`window_end` + `selector` (`latest`, `any`, `all`) | time reference; default = latest record available at `as_of` |
| `direction`, `threshold` (+`unit`), `trend_method` (`endpoints`, `monotonic`) | trend claims |
| `tolerance_abs`, `tolerance_rel` | override precision rules |
| `patient_id`, `encounter_id` | optional; must agree with the verification target |
| `text` | original sentence (kept for the report) or free text for `kind="text"` |

Full details: [docs/schema.md](https://github.com/jiw3026/medtrace/blob/main/docs/schema.md). MIMIC-IV-style column names can be mapped with
`load_evidence(path, field_map=MIMIC_IV_LABEVENTS_FIELD_MAP)` or `--preset mimic-iv-labevents`
(see [docs/mapping.md](https://github.com/jiw3026/medtrace/blob/main/docs/mapping.md)). No restricted dataset is bundled or required.

## Concepts

MedTrace ships ~90 common lab and vital-sign concepts (CBC indices and differential, coagulation,
liver/pancreas enzymes, lipids, iron studies, eGFR by equation, ESR and more since 0.2.0) (`medtrace concepts`). Matching is by exact
name/alias/code — **never** by string similarity, so `troponin i` is never compared with `troponin t`.
Unknown names become `custom:` concepts that only match the same name and only convert within one dimension.
Map your own names and codes:

```python
from medtrace import Auditor, ConceptRegistry, Concept

reg = ConceptRegistry()
reg.add_alias("potassium", "K+ (serum)", codes=["50971", "2823-3"])   # e.g. MIMIC itemid, LOINC
reg.register(Concept("ammonia", "Ammonia", ("mass_concentration", "molar_concentration"), "umol/L",
                     aliases=("nh3",), molar_mass=17.031))
auditor = Auditor(registry=reg)
```

## Free text (limited, by design)

`kind="text"` claims are parsed only if the **whole** sentence matches a simple single-fact pattern such as
"Potassium is 5.8 mmol/L", "Lactate above 2 mmol/L" or "Creatinine increased". Negations, hedges, multiple
facts, "from X to Y", unknown concepts or units are rejected and reported as `NOT_VERIFIABLE`. Try it:
`medtrace parse "Potassium is 5.8 mmol/L. Potassium might be high"`. For real use, extract structured claims
with your own pipeline and verify those.

## Not supported in v0.1.0 (known limitations)

* Full natural-language understanding, diagnoses, medications, procedures, imaging findings, free-text notes.
* Categorical / textual results (`positive`, `<0.01`, `>1000`), reference ranges, "high/low/normal" claims.
* Specimen-aware matching: specimen must be encoded in the concept (serum vs urine glucose are different
  concepts you must register separately); arterial vs venous gases are not distinguished.
* HbA1c NGSP % ↔ IFCC mmol/mol and other non-linear conversions; mass ↔ molar for concepts without a molar
  mass; unit strings outside the built-in table (`M`, `mM`, `mm` are rejected as ambiguous).
* eICU-style relative time offsets (convert them to absolute timestamps first). No dataset-specific adapters.
* Trend analysis uses endpoints (or strict monotonicity), not statistical trend tests. A trend claim without a
  window is compared over all available records: a sentence about part of the course ("dropped from 12.4 to
  9.4" after an earlier rise) can come back CONTRADICTED although it is true. Give such claims a window.
* Records without `available_at` are assumed available at `measured_at` (flagged `AVAILABILITY_ASSUMED`); use
  `availability_policy="strict"` to refuse the assumption.
* Identifiers are compared as strings (case-sensitive) after trimming; `12345.0` is normalised to `12345`.
* Precision is inferred from how a number is written: pass values as strings (`"5.80"`) when trailing zeros
  matter, because JSON/float parsing drops them. Precision is never coarser than ±0.5 (`"1e2"` means 100 ± 0.5).
* A relevant record that cannot be used (bad value/unit/timestamp) downgrades the verdict to
  `INSUFFICIENT_EVIDENCE` rather than being silently skipped; clean your data to get decisive results.
* Column/key names must match the schema exactly; near misses such as `Available_At` are rejected by the
  loaders (and such records are excluded when passed as Python dicts). Bare `Na` is not an alias for sodium
  (`NA` means missing); use `sodium` or `Na+`. Bare `C`/`F` are not accepted as temperature units.

See [docs/limitations.md](https://github.com/jiw3026/medtrace/blob/main/docs/limitations.md) for the complete list.

## Privacy

* All processing is local and in memory; MedTrace makes no network calls and has no telemetry.
* Log messages contain counts only, never identifiers or values; the library installs no log handlers.
* HTML reports escape all input, load no external resources, and set a restrictive Content-Security-Policy.
  CSV exports neutralise spreadsheet formula injection.
* Reports **do** contain the patient identifiers and values you supplied (that is their purpose) — treat
  them like the source data. Extra input columns (e.g. names, dates of birth) are **not** copied into reports
  unless you opt in with `Auditor(include_metadata=True)` / `--include-metadata`.
* The text summary escapes control characters, so AI-generated claim ids cannot forge lines or inject
  terminal escape sequences. Bundled examples and tests use synthetic data only.

## Documentation

[Python API](https://github.com/jiw3026/medtrace/blob/main/docs/api.md) · [CLI](https://github.com/jiw3026/medtrace/blob/main/docs/cli.md) · [Schema](https://github.com/jiw3026/medtrace/blob/main/docs/schema.md) · [Rules & statuses](https://github.com/jiw3026/medtrace/blob/main/docs/rules.md) ·
[Mapping your data](https://github.com/jiw3026/medtrace/blob/main/docs/mapping.md) · [Release checklist](https://github.com/jiw3026/medtrace/blob/main/docs/release-checklist.md) · [Usability test](https://github.com/jiw3026/medtrace/blob/main/docs/usability-test-protocol.md) · [Verify it yourself](https://github.com/jiw3026/medtrace/blob/main/docs/verification.md) · [Validation cases](https://github.com/jiw3026/medtrace/blob/main/docs/validation-cases.md) · [Limitations](https://github.com/jiw3026/medtrace/blob/main/docs/limitations.md) · [Release notes](https://github.com/jiw3026/medtrace/blob/main/docs/release-notes-0.1.0.md) · [Changelog](https://github.com/jiw3026/medtrace/blob/main/CHANGELOG.md) ·
[Contributing](https://github.com/jiw3026/medtrace/blob/main/CONTRIBUTING.md) · [Security](https://github.com/jiw3026/medtrace/blob/main/SECURITY.md)

## License

Apache License 2.0. MedTrace is research and engineering tooling; it is provided "as is" without warranty and
is not intended for diagnosis or treatment decisions.
