# Release readiness checklist — v0.1.0

Status as of 2026-12-09. "Done" means actually executed; anything that needs the owner's accounts or a machine
not available to the developer is marked as such.

| # | item | status | evidence |
|---|---|---|---|
| 1 | Core verification bugs fixed (audits A/B, owner review 3) | done | `tests/test_audit_a.py`, `test_audit_b.py`, `test_review3.py`, CHANGELOG |
| 2 | Partial `available_at` warning + `availability_policy="strict"` | done | `test_review3.py::test_P0_*` |
| 3 | Mutation check distinguishes KILLED / SURVIVED / INVALID / SKIPPED, baseline required | done | `scripts/mutation_check.py`, `tests/test_mutation_harness.py`; 30/30 KILLED |
| 4 | Unit constants checked against an independent reference | done | `scripts/check_unit_constants.py`, `docs/units-reference.md` |
| 5 | MIMIC-IV Demo validation script | done (script); **real-data run pending** | `validation/validate_mimic_demo.py`; run on a synthetic file with the MIMIC layout only — PhysioNet was not reachable from the build environment |
| 6 | Independent benchmark (1,000 cases) | done | `benchmark/`, results in `benchmark/results/RESULTS.md` |
| 7 | End-to-end LLM audit example | done | `examples/llm_audit/` |
| 8 | Notebooks 01–03 execute in a clean environment | done (local) | executed with nbclient in a fresh venv; CI job `notebooks` |
| 9 | Claim-extraction recipe, Promptfoo/DeepEval adapters | done; **Promptfoo CLI run pending (CI job `integrations`)** | `recipes/`, `integrations/` (DeepEval run locally; Promptfoo assertion tested as a function; the CLI could not be installed in the developer environment) |
| 10 | Playground (in-browser, real package): all results, error handling, downloads, code copy, strict default, CSP, EN/KO | done; 36/36 browser tests in Chromium; **Firefox/WebKit not run yet (CI gate fails on any skip); real phones by owner** | `playground/`, `docs/browser-test-report.md` |
| 11 | Package name `medtrace` free on PyPI | checked 2026-12-06 (404 on pypi.org) — re-check before upload | |
| 12 | Repository URL `jiw3026/medtrace` in metadata | done | `scripts/release_check.py` |
| 13 | Wheel/sdist identical to the commit; SHA256SUMS; secret scan incl. history | done (local) | `scripts/release_check.py` |
| 14 | Linux / Windows / macOS CI, Python 3.10–3.14 | **pending — needs the GitHub repository** | `.github/workflows/ci.yml` |
| 15 | TestPyPI upload, download checksum = build, reinstall | **pending — needs trusted publisher** | `release.yml` jobs `testpypi`, `testpypi-verify` |
| 16 | PyPI release: release assets = TestPyPI files = SHA256SUMS checked **before** upload, PyPI checksums after, reinstall on 3 OSes | **pending — owner approval** | `release.yml` jobs `pypi-precheck`, `pypi`, `pypi-checksums`, `pypi-verify` |
| 17 | MedTrace-Bench on Hugging Face, Playground Space | pending (owner account) | `benchmark/DATASET_CARD.md`, `playground/README.md` |
| 18 | External users (3–5) | after release | `docs/usability-test-protocol.md` |
| 19 | Version shown consistently (package, wheel name, Playground bundle, CHANGELOG, release notes) | done | `tests/test_docs.py::test_version_is_consistent_everywhere` |
| 20 | Links between GitHub, PyPI, Hugging Face, Colab | offline check done (every repo/Colab link points to an existing file); **online check after going public** | `scripts/check_links.py [--online]` |
| 21 | Issue / feature-request / PR templates, next-release procedure | done | `.github/ISSUE_TEMPLATE/`, `docs/releasing.md` |
| 22 | Independent clinical review of rules and units | not done; v0.1.0 is released as a research/developer toolkit, not as clinically reviewed | `docs/rules.md`, `docs/units-reference.md` |
| 23 | TestPyPI uploads only wheel + sdist (`SHA256SUMS` kept as release asset) | done (workflow reviewed; runs on first tag) | `release.yml` job `testpypi` |
| 24 | Reproducible build: pinned toolchain, LF line endings; CI checks the bundle has the wheel's exact files on 3 OSes; the release workflow builds the Space bundle from the release wheel (same sha256 enforced) | done; first CI run found that wheel *bytes* differ between machines (zlib), files identical — design changed accordingly | `requirements/build-constraints.txt`, `.gitattributes`, `scripts/check_bundle.py` |
| 25 | Korean README, Korean Playground interface, social preview image, adoption-metrics doc | done | `README.ko.md`, `playground/`, `docs/assets/social-preview.png`, `docs/adoption-metrics.md` |

Release when 1–16 are done. 17–18 can follow within days.
