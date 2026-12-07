# Changelog

All notable changes are documented here. The project follows [Semantic Versioning](https://semver.org/);
while the version is `0.x`, minor releases may change the API.

## [0.1.0] - unreleased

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
