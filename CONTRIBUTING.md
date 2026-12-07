# Contributing to MedTrace

Thanks for helping! MedTrace values **correctness over coverage of features**: a check that sometimes reports
`SUPPORTED` for a wrong claim is worse than no check.

## Setup

```bash
git clone https://github.com/OWNER/medtrace && cd medtrace
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
pytest                    # full suite
pytest -m "not perf"      # skip performance tests
ruff check src tests
```

## Rules for changes

1. **Bug fixes start with a failing test** that reproduces the bug (add it to `tests/test_regression.py` or the
   relevant module), then fix, then run the whole suite.
2. Any new rule must document its decision in `docs/rules.md` and add tests for: a SUPPORTED case, a
   CONTRADICTED case, an absence-of-evidence case (must not be CONTRADICTED) and malformed input.
3. Never use string similarity to match concepts or units. New conversions need a cited constant.
4. No runtime dependencies in the base package. Optional extras only.
5. **Never commit real patient data**, including MIMIC/eICU or other credentialed datasets, in code, tests,
   issues or screenshots. Use synthetic data.
6. Keep logs free of identifiers and values.

## Releasing (maintainers)

One-time setup:

1. Replace the `OWNER` placeholder (pyproject.toml, README.md, CONTRIBUTING.md) with the real GitHub account;
   the release workflow refuses to run while it is present.
2. On test.pypi.org and pypi.org add a *pending trusted publisher*: project `medtrace`, owner/repository of
   this repo, workflow `release.yml`, environment `testpypi` (TestPyPI) / `pypi` (PyPI).
3. In GitHub → Settings → Environments create `testpypi` and `pypi`; give `pypi` required reviewers.

Each release:

1. Update `src/medtrace/_version.py`, `CHANGELOG.md` and the release notes.
2. Push a tag `vX.Y.Z` → build, tests, install checks, TestPyPI upload, re-install from TestPyPI, and a
   **draft** GitHub Release containing exactly those files.
3. Check the draft, then publish it → the same files are uploaded to PyPI after approval of the `pypi`
   environment and re-installed on Linux, Windows and macOS.
