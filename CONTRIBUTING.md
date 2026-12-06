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

1. Update `src/medtrace/_version.py` and `CHANGELOG.md`.
2. Push a tag `vX.Y.Z` → the `release` workflow builds, tests the wheel, and publishes to TestPyPI.
3. Verify `pip install -i https://test.pypi.org/simple/ medtrace==X.Y.Z` in a clean environment.
4. Publish a GitHub Release → the workflow publishes to PyPI after approval of the `pypi` environment.
