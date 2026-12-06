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
