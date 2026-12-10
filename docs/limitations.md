# Known limitations (v0.1.0)

MedTrace is deliberately narrow: it verifies structured claims against structured numeric observations.

## Scope

* It checks **consistency with the supplied records only**, not clinical correctness or safety. Wrong or
  incomplete source data produce wrong verdicts.
* No diagnoses, medications, procedures, allergies, imaging findings, microbiology or free-text notes.
* No categorical results (`positive`, `trace`), censored values (`<0.01`, `>1000`), reference ranges or
  qualitative claims ("potassium is high", "normal renal function").

## Concepts and units

* Concept matching is exact (name, alias, registered code). Specimen and method are not modelled — encode
  them in the concept (e.g. register `urine glucose` separately). Arterial vs venous blood gases, point-of-care
  vs central lab are not distinguished unless you register them as different concepts.
* The built-in registry ships **no** LOINC codes; register codes yourself.
* Unit strings are parsed from a fixed table. `M`, `mM`, `uM`, `mm` are rejected as ambiguous; bare `m` means
  metre. Unknown units are never guessed.
* Non-linear conversions (HbA1c % ↔ mmol/mol) and mass ↔ molar conversions for concepts without a molar mass
  are not supported. U/L and IU/L are treated as identical.

## Numbers and precision

* Precision is inferred from the written form. JSON numbers lose trailing zeros (`5.80` → `5.8`); pass strings
  when that matters. Python floats use their shortest representation.
* In `reported` mode an integer claim (`6`) matches records that round to it (5.5–6.5).

## Time

* Naive timestamps require `assume_timezone`; ambiguous/non-existent local times around DST transitions are
  resolved by Python's default (`fold=0`).
* Records without `available_at` are assumed available at `measured_at` (a warning is added to the report when
  no record has `available_at`, because late-reported results cannot then be detected).
* `observed_at` with a tolerance treats all records in the tolerance window as one time point.

## Trends

* Endpoint comparison (or strict monotonicity); no regression, smoothing or statistical significance.
* Reporting precision is used as the noise band; analytical/biological variation is not modelled — use
  `threshold` for clinically meaningful change.

## Text

* The parser handles short single-fact English sentences only. Everything else is `NOT_VERIFIABLE`.

## Engineering

* Single-process, in-memory. Measured up to 400,000 records / 16,000 claims in one call (~13 s indexing,
  ~6 s verification on a 2-vCPU container, see release notes). Memory use is roughly 30x the CSV file size
  (a 61 MB / 1M-row CSV needed ~1.8 GB); split larger datasets per patient or batch.
* Identifiers are case-sensitive strings.
* No dataset-specific adapters (MIMIC-IV / eICU) beyond a column-name preset.

## Validation evidence

* MedTrace-Bench (1,000 synthetic cases): 100 % agreement means the implementation matches **predefined synthetic
  scenarios under the documented policy**. It is not clinical accuracy and not general LLM hallucination-detection
  performance; the labelling policy and the rules come from the same specification.
* Verification coverage counts only claims the benchmark marks as checkable from structured records. Diagnoses,
  reasoning, recommendations and free-text findings are outside MedTrace's scope (`NOT_VERIFIABLE`).
* Real EHR data (MIMIC-IV 3.1, 1,000 patients): only 47 % of lab rows use concepts registered in 0.1.0; 0.2.0 adds
  the most frequent unregistered tests (CBC indices, differential, PT/PTT, eGFR, liver enzymes, lipids). Claims about
  other tests are not verified. Single-letter labels (H, I, L: hemolysis/icterus/lipemia indices) stay unregistered. Verification takes about 0.2 s per claim when one index holds ~600,000 records;
  index one patient or admission at a time for large datasets.
* Trend claims extracted without their time window are compared over the whole record and can be contradicted
  although the sentence was about a sub-interval (seen 3 times in the LLM audit example).

## Playground

* The online Playground downloads the Pyodide Python runtime (~13 MB) from cdn.jsdelivr.net on first visit; it does
  not work offline or where that CDN is blocked. The library itself never uses the network.
* It uses one fixed synthetic patient id (`P001`) and is intended for synthetic data only.
* The Korean interface translates the page only. The free-text parser understands a limited set of English
  sentences; Korean (or any other language) sentences are reported `NOT_VERIFIABLE`, never verified.
* Browser-tested automatically in Chromium, Firefox and WebKit (desktop and phone-sized viewports). Real iOS/Android
  devices are covered only by viewport emulation.
