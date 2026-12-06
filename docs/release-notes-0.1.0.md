# MedTrace 0.1.0 — release notes

First public release: offline verification of AI-generated clinical statements against structured records.

## Highlights

* Five explicit statuses; absence of evidence is never reported as a contradiction.
* Numerical, unit, temporal, identity, trend, availability, provenance and conflict checks with a full
  per-claim audit trail (`checks`, `evidence_used`, `excluded`, `flags`).
* Look-ahead detection (`as_of` cutoff on measurement **and** availability time).
* Zero runtime dependencies; no network, no telemetry; Python 3.10–3.14; Linux/macOS/Windows (pure Python).
* JSON/JSONL/CSV/TSV input, column mapping (MIMIC-IV labevents preset), JSON/HTML/CSV reports, CLI with
  CI-friendly exit codes.

## Verification record (pre-release, 2026-12-06)

Performed in a Linux x86-64 CPU-only container (2 vCPU). Windows and macOS are covered by the GitHub Actions
matrix but had **not** been executed at the time of writing.

| step | result |
|---|---|
| test suite from source (Python 3.13) | 345 passed |
| test suite against the *installed wheel*, outside the source tree | 340 passed, 2 skipped (doc tests need the repo) on Python 3.10, 3.11, 3.12, 3.13 and 3.14 |
| branch coverage | 96 % overall, 98 % `engine.py` |
| property-based tests (Hypothesis) | 13 properties, ~4,000 generated cases per run |
| `python -m build`, `twine check --strict` | wheel + sdist pass |
| fresh venv install of wheel with `--no-index` (no network) | pass on 3.10, 3.11, 3.12, 3.13; only `medtrace` installed |
| fresh venv install of sdist | pass (3.12) |
| upload with `twine` to a local package index, then `pip install medtrace==0.1.0 --index-url <index>` | pass (stand-in for TestPyPI) |
| TestPyPI / PyPI | **not yet performed** (requires the maintainer's account / trusted publisher) |

Performance (installed wheel, Python 3.12, no other load):

| records | claims | index | verify | JSON+HTML |
|---|---|---|---|---|
| 14 | 14 | – | 1.8 ms | – |
| 20,000 | 800 | 0.40 s | 0.24 s | 0.43 s |
| 80,000 | 3,200 | 1.88 s | 0.86 s | 1.25 s |
| 200,000 | 8,000 | 5.17 s | 2.68 s | 3.57 s |
| 400,000 | 16,000 | 12.99 s | 6.28 s | 6.76 s |

## Bugs found and fixed during development

Each has a regression test in `tests/test_regression.py` (or the noted module).

1. `"M"` (molar) was normalised to `m` and parsed as **metre**. Ambiguous symbols (`M`, `mM`, `uM`, `nM`,
   `pM`) are now rejected.
2. Blank CSV cells (e.g. `observed_at=""`) were treated as provided values, making every CSV trend claim
   `NOT_VERIFIABLE`. Empty strings now mean "not provided".
3. `allow_undated=True` had no effect when `as_of` was set (the default window end was treated as an explicit
   window).
4. Same-time records that disagreed produced `CONFLICTING_EVIDENCE` even when both records agreed *about the
   claim* (e.g. `> 139` with 140 and 141). Conflict now only changes the status when it changes the verdict;
   it is always flagged.
5. Timestamps near `datetime` limits (`0001-01-01T00:00+01:00`) crashed with `OverflowError`.
6. `"0e400"` crashed (`OverflowError`) and `"0e3"` implied a precision of ±500, which could have matched
   almost anything. Zero mantissas now get unit precision.
7. `medtrace concepts | head` printed a `BrokenPipeError` traceback.
8. The cross-patient mix-up search scanned every record of a concept for each unsupported claim
   (quadratic). It now uses a sorted value index and is skipped for inequality claims.
9. Test-infrastructure fixes: the install verifier mis-parsed `pip freeze` output for local files; a privacy
   test checked global `sys.modules` and failed on Python 3.10 because pytest itself imports `urllib`.

## Known limitations

See [limitations.md](limitations.md).
