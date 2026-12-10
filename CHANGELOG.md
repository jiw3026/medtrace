# Changelog

All notable changes are documented here. The project follows [Semantic Versioning](https://semver.org/);
while the version is `0.x`, minor releases may change the API.

## [Unreleased]

### Added — concept and unit coverage (from the MIMIC-IV 3.1 coverage analysis)
- ~40 new concepts: MCV, MCH, MCHC, RDW (CV and SD), PT, PTT, eGFR (MDRD) and eGFR (CKD-EPI 2021) as separate
  concepts, WBC differential (% and absolute count as separate concepts), reticulocytes, LDH, CK, CK-MB, lipase,
  amylase, GGT, direct bilirubin, total protein, fibrinogen, base excess, total CO2, iron, transferrin, vitamin B12,
  folate, HDL and LDL cholesterol, serum osmolality, ESR.
- New aliases for MIMIC-IV labels (`Alanine Aminotransferase (ALT)`, `Asparate Aminotransferase (AST)`,
  `Cholesterol, Total`, `% Hemoglobin A1c`).
- New units: fL (µm³), pg, mL/min/1.73m², mm/h (mm/hr), mOsm/kg; `sec` accepted as seconds.
- Deliberately not added: bare `eGFR`/`GFR`, the 2009 CKD-EPI equation, and the H/I/L serum indices.
- Molar masses of the new concepts are checked by `scripts/check_unit_constants.py`.

### Validation
- MIMIC-IV 3.1 (1,000 random patients): 1,000/1,000 injected-error cases agree with the independent reference,
  0 false support; 47 % of lab rows use registered concepts; ~0.2 s per claim on a 600 k-record index
  (`validation/results/mimic-iv-3.1-sample1000.md`). `validate_mimic_demo.py` gained `--max-subjects` and
  `--dataset-label`.

### Release process (no change to the package)
- 0.1.0 was published to PyPI on 2026-12-10 from the GitHub Release, after TestPyPI upload, checksum comparison
  and install checks on Linux, Windows and macOS (wheel sha256 `ecef8ea9…`, sdist `ac7b81bc…`).
- Release workflow fixes found during that release: the build-only `PIP_CONSTRAINT` is set with an absolute path on
  the build step only; index files are compared through the index JSON API
  (`.github/release-tools/compare_with_index.py`) instead of `pip download`, which tried to build the sdist on
  TestPyPI.
- `playground/medtrace_bundle.json` is now the bundle attached to the v0.1.0 Release (built from the published wheel).

## [0.1.0] - 2026-12-10

First public release.

### Added
- `Auditor.verify()` for structured value and trend claims against structured clinical records, with
  statuses `SUPPORTED`, `CONTRADICTED`, `INSUFFICIENT_EVIDENCE`, `CONFLICTING_EVIDENCE`, `NOT_VERIFIABLE`.
- Numerical verification with reported-precision, exact and explicit-tolerance modes; comparators.
- Concept-aware unit parsing and conversion (mass/molar/equivalent via molar mass and valence).
- Temporal verification: `as_of` cutoff on measurement and availability time, `observed_at` and windows,
  timezone normalisation, look-ahead (future information) detection.
- Identity verification: patient and encounter restriction, mismatch and mix-up detection.
- Trend verification (endpoints / monotonic, thresholds, ambiguity handling).
- Evidence availability explanations, record-level provenance, same-time conflict detection, duplicate handling.
- Limited single-sentence text parser that rejects anything it cannot fully interpret.
- Built-in registry of ~50 lab and vital-sign concepts; custom concepts, aliases and codes.
- JSON / JSONL / CSV / TSV loaders with column mapping (incl. MIMIC-IV labevents preset).
- Reports: text summary, strict JSON, CSV, self-contained escaped HTML.
- CLI: `medtrace verify | example | concepts | parse`, `--fail-on` exit codes.
- Synthetic example data, test suite (unit, integration, end-to-end, property-based, regression,
  malformed-input, privacy, performance, installation), GitHub Actions CI and release workflows.

### Fixed before release (independent audit A — verification logic)
- A newer record with an unusable value/unit/timestamp was skipped silently, letting an older record decide
  "latest" (false support). Such records now downgrade the verdict to `INSUFFICIENT_EVIDENCE`.
- "stable" trend claims were supported despite large excursions inside the window; the whole range is now checked.
- Records outside the claimed time/window that were not yet available at `as_of` produced `CONTRADICTED`.
- Ambiguous (within-precision) changes were counted as a direction in trend look-ahead checks.
- Differing codes (e.g. blood vs urine glucose item ids) were ignored when names matched; name/code conflicts
  were resolved silently.
- Loaders accepted near-miss column names (`Available_At`), whitespace-duplicate CSV headers and duplicate JSON keys.
- `NA` resolved to sodium; `allow_undated` ignored `available_at`; `"12345.0"` id strings were not normalised;
  scientific notation widened tolerance (`"1e2"` ±50); parser accepted `=>`/`=<` and missed `n't`;
  unit aliases `gr/dl`, bare `C`/`F` removed, `mIU/mL` added.

### Fixed before release (independent audit B — packaging, security, exceptions, usability)
- CSV loading used `str.splitlines()`: quoted multi-line cells and Unicode line separators were corrupted;
  JSONL with U+2028 was rejected; cells over 128 KB failed. Empty CSV header names are rejected.
- NaN / `pd.NA` / `NaT` in claim and record fields are treated as missing (DataFrame claims now match lists;
  `pd.NA` no longer raises).
- Huge integers (`10**400`), oversized tolerances and deeply nested JSON/metadata no longer raise raw errors.
- CLI: file/permission/OS errors exit 2 with a one-line message (never a traceback with exit 1); unexpected
  errors exit 3; warnings go to stderr with `-q`; `--fail-on` fails when there is nothing to verify;
  `--claims-format` / `--evidence-format`; example command is shell-quoted; `parse` prints ASCII JSON.
- Text summary escapes control characters (no forged lines / terminal escapes from claim ids) and no longer
  crashes on non-UTF-8 consoles. CSV export has a UTF-8 BOM for Excel.
- Wrong-typed claim fields are `NOT_VERIFIABLE` (`claim.schema`) instead of being coerced; wrong-typed
  arguments raise clear `TypeError`s; non-scalar record ids are reported as data issues.
- `field_map` collisions are order-independent and never drop data (`source_<name>`); duplicate targets and
  empty sources are rejected.
- Privacy: extra input columns are no longer copied into reports by default (`include_metadata=False`).
- Packaging: `hatchling>=1.27`; README links are absolute (PyPI); Python 3.14 documented; release workflow
  publishes to PyPI exactly the files verified on TestPyPI (via a draft GitHub Release), refuses placeholder
  URLs, uses `skip-existing` on TestPyPI; ruff pinned; Dependabot for Actions; CI job without `tzdata` on Windows.

### Owner review 3 (2026-12-07)
- **Fixed:** a record without `available_at` was silently treated as available at `measured_at` when other
  records had one. Results relying on that assumption are now flagged `AVAILABILITY_ASSUMED` (with a warn check
  and `available_at_source` in provenance), the report lists how many records lack it, and
  `availability_policy="strict"` (CLI `--availability-policy strict`) never assumes: such records are not used and
  block a verdict when they fall in the deciding scope.
- **Fixed:** `scripts/mutation_check.py` counted any pytest failure as "killed" and dropped skipped mutations from
  the denominator. It now requires a passing baseline, verifies the mutated copy is imported, and reports
  KILLED / SURVIVED / INVALID / SKIPPED; only all-KILLED passes.
- **Changed:** sodium, potassium and chloride accept mass concentration (mg/dL) via molar mass; unit errors that
  were previously NOT_VERIFIABLE ("K 5.8 mg/dL") are now CONTRADICTED. Unsupported units are described as
  "not supported by the current concept definition", not impossible.
- **Fixed (found by the MIMIC-layout validation run):** MIMIC label spellings `Calcium, Total`, `Bilirubin, Total`,
  `INR(PT)` and units `units` (pH), `#/uL` did not resolve.
- **Added:** independent unit-constant check, MIMIC-IV demo validation script, MedTrace-Bench (1,000 cases,
  labels independent of MedTrace), claim-extraction recipe, Promptfoo/DeepEval adapters, three notebooks,
  in-browser Playground, release check (artifacts vs commit, checksums, secret scan), usability test protocol.
- Property-based tests skip cleanly when `hypothesis` is not installed; the network-module test compares against a
  baseline interpreter.

### Launch preparation (2026-12-09)
- **Fixed (Playground):** with several claims only the first result was shown. All results are listed with a
  status summary; selecting a result highlights its deciding records.
- **Fixed (Playground):** invalid or empty input left the previous successful result on screen; non-array records
  JSON was silently treated as "no records". Any input or engine error now clears results and downloads.
- **Changed (Playground):** strict availability policy is the default; results are marked stale after edits;
  Reset, JSON/HTML report download and "Copy Python code" (reproduces the run locally) were added; one claim per
  line is accepted; no web fonts or other third-party requests except the Pyodide runtime, enforced by a
  Content-Security-Policy; clear message when the runtime cannot be downloaded; phone layout fixed for long statuses.
- **Added:** browser end-to-end tests (`tests_browser/`, Playwright; every example checked against CPython),
  CI jobs `browser` (Chromium, Firefox, WebKit) and `integrations` (real Promptfoo CLI and DeepEval runs),
  `pypi-precheck` release job (release assets vs TestPyPI files vs `SHA256SUMS` before upload), issue and PR
  templates, `docs/releasing.md`, `scripts/check_links.py`, demo GIF recorded from the real page.

### Release candidate fixes (2026-12-09)
- **Fixed (release):** the TestPyPI step passed `dist/` including `SHA256SUMS` to the publish action; only the wheel
  and sdist are uploaded now (`SHA256SUMS` remains a release asset).
- **Fixed (CI):** a browser that cannot start now fails the `browser` job (`MEDTRACE_REQUIRE_BROWSERS=1`) and
  `tests_browser/check_junit.py` requires every browser to pass the same, non-zero number of tests.
- **Fixed (build):** pinned build toolchain (`requirements/build-constraints.txt`, `hatchling==1.33.0`) and
  `.gitattributes` (LF on every OS) so the wheel is reproducible; `scripts/check_bundle.py` proves in CI (all three
  OSes) and in the release workflow that the Playground bundle equals the built wheel.
- **Changed (Playground):** opens on the "Several claims" example; English/Korean interface switch.
- **Fixed (first CI run, 2026-12-10):** JSON nesting is now limited to 512 levels by an explicit check before
  parsing; newer Python 3.14 builds parse 50,000 levels without a RecursionError, which gave a different error
  message (input was still rejected).
- **Changed (release):** the wheel's files are reproducible, but its sha256 depends on the zlib build of the Python
  that built it (developer machine vs CI). `check_bundle.py` therefore requires identical files and only reports a
  sha256 difference; the release workflow builds `medtrace_bundle.json` from the release wheel itself (same sha256,
  enforced) and attaches it to the GitHub Release for upload to the Space.
- **Added:** `README.ko.md`, social preview image, `docs/adoption-metrics.md`; README states the scope (research and
  developer toolkit) and marks MIMIC, Promptfoo CLI, Firefox and WebKit results as pending.
