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

## Verification record (pre-release, 2026-12-07, after independent audits)

Performed in a Linux x86-64 CPU-only container (2 vCPU). Windows and macOS are covered by the GitHub Actions
matrix but had **not** been executed at the time of writing.

| step | result |
|---|---|
| test suite from source (Python 3.13) | 412 passed |
| test suite against the *installed wheel*, outside the source tree | 407 passed, 2 skipped (doc tests need the repo) on Python 3.10, 3.11, 3.12, 3.13 and 3.14 |
| branch coverage | 95 % overall, 97 % `engine.py` |
| property-based tests (Hypothesis) | 13 properties, ~4,000 generated cases per run |
| `python -m build`, `twine check --strict` | wheel + sdist pass |
| fresh venv install of wheel with `--no-index` (no network) | pass on 3.10, 3.14 (and 3.11–3.13 before the audit fixes); only `medtrace` installed |
| fresh venv install of sdist | pass (3.12) |
| upload with `twine` to a local package index, then `pip install medtrace==0.1.0 --index-url <index>` | pass before the audit fixes (stand-in for TestPyPI) |
| TestPyPI / PyPI | **not yet performed** (requires the maintainer's account / trusted publisher) |

Performance (installed wheel, Python 3.12):

| records | claims | index | verify | JSON+HTML |
|---|---|---|---|---|
| 14 | 14 | – | 2.1 ms | – |
| 80,000 | 3,200 | 2.7 s | 1.4 s | 1.5 s |
| 400,000 | 16,000 | 14.7 s | 8.8 s | 8.5 s |

## Independent audits

Two reviewers that had not written the code audited it separately: **A** (verification logic and data
handling, focused on false support) and **B** (packaging, security, exception handling, usability). Every
confirmed finding was first reproduced as a failing test (`tests/test_audit_a.py`, `tests/test_audit_b.py`),
then fixed, then the full suite and install checks were re-run. See CHANGELOG.md for the complete list. The
most important ones:

* **A1 (false support):** a newer record with an unusable unit/value/timestamp was skipped, so an outdated
  value was reported `SUPPORTED`. Now `INSUFFICIENT_EVIDENCE` with `UNUSABLE_NEWER_RECORD`.
* **A2 (false support):** "stable" claims were supported despite large swings inside the window.
* **A3:** records outside the claimed window could make a claim `CONTRADICTED` via the look-ahead rule.
* **A5:** different codes (e.g. blood vs urine glucose item ids) sharing a label were compared.
* **A6 / B1:** near-miss column names (`Available_At`) and whitespace-duplicate headers silently produced
  wrong data.
* **B2–B6:** CSV line handling, NaN/`pd.NA`, overflow and recursion errors, CLI tracebacks with exit code 1.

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

## Owner review 3 and adoption work (2026-12-07)

* Partial `available_at` is now flagged per result (`AVAILABILITY_ASSUMED`) and `availability_policy="strict"`
  refuses the assumption.
* The mutation harness classifies KILLED / SURVIVED / INVALID / SKIPPED with a mandatory baseline: 30/30 KILLED.
* Unit constants agree with an independent recomputation from IUPAC atomic weights and published SI factors.
* **MedTrace-Bench v0.1** (1,000 synthetic cases, labels built without MedTrace): accuracy 1.000, false support
  rate 0.000 — this shows consistency with the documented rules, not that the rules fit every use. Building it,
  disagreement between MedTrace and the generator exposed one *generator* bug (fixed, invariant added).
* **MIMIC-IV layout validation:** on a synthetic file with the MIMIC-IV labevents layout the pipeline found real
  gaps (label spellings with commas, `INR(PT)`, unit `units`, `#/uL`), now fixed; after the fix 900/900 injected
  cases matched the independent reference. **The run on the real MIMIC-IV demo is still pending** (PhysioNet was
  not reachable from the build environment): `python validation/validate_mimic_demo.py --data-dir <demo>`.
* **LLM audit example:** 20 synthetic patients, answers and claim extraction produced by an LLM in separate
  sessions; 168 claims, 0 false support among 102 independently re-checked value claims; 3 false alarms caused by
  trend claims without a window (documented, recipe updated).
* Notebooks 01–03 execute top to bottom in a clean environment; Promptfoo/DeepEval adapters; Playground.

## Known limitations

See [limitations.md](limitations.md).
