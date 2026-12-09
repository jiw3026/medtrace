# Releasing a new version

The procedure for every release after 0.1.0. One-time account setup (trusted publishers, environments) is in
[CONTRIBUTING.md](../CONTRIBUTING.md#releasing-maintainers). Nothing is published to PyPI without the owner
publishing the draft GitHub Release **and** approving the `pypi` environment.

## 1. Prepare (on `main`)

1. Fix or add behaviour **test first**; run the full local gate:

   ```bash
   python -m pytest                                   # unit, regression, property, docs tests
   ruff check src tests
   python scripts/mutation_check.py                   # every mutation must be KILLED
   python scripts/validation_cases.py && python scripts/check_unit_constants.py
   python benchmark/check_bench.py && python benchmark/evaluate.py --out bench-results
   ```

2. Bump the version in `src/medtrace/_version.py` (semantic versioning: a change of any verdict for the same input
   is at least a minor version and must be listed under "Changed verdicts" in the CHANGELOG).
3. Update `CHANGELOG.md` and add `docs/release-notes-X.Y.Z.md` (what changed, what was run, known limitations).
4. Rebuild the Playground bundle from the new wheel and run the browser tests. Build with the pinned toolchain so
   the wheel is reproducible (CI rebuilds it and `scripts/check_bundle.py` must match):

   ```bash
   PIP_CONSTRAINT=requirements/build-constraints.txt python -m build
   python playground/build_bundle.py dist/medtrace-X.Y.Z-py3-none-any.whl
   python -m pytest tests_browser            # needs: pip install playwright && python -m playwright install
   ```

5. `python scripts/release_check.py dist` must pass (artifacts equal the commit, checksums, secret scan,
   version consistency). Commit, push, and wait for CI to be green on all operating systems.

## 2. Tag → TestPyPI → draft Release (automatic)

```bash
git tag -a vX.Y.Z -m "MedTrace X.Y.Z" && git push origin vX.Y.Z
```

`release.yml` builds, tests, uploads to **TestPyPI**, downloads the files back and compares their SHA-256 with the
build, installs from TestPyPI on a clean runner, then creates a **draft** GitHub Release with the wheel, sdist and
`SHA256SUMS`.

## 3. Owner review → PyPI

1. Open the draft Release. Check the version, the notes, and that `SHA256SUMS` lists the two files.
2. Optionally install from TestPyPI yourself:
   `pip install -i https://test.pypi.org/simple/ --extra-index-url https://pypi.org/simple/ medtrace==X.Y.Z`
3. Publish the Release. `pypi-precheck` compares the release assets with TestPyPI and `SHA256SUMS` **before**
   anything is uploaded; then the `pypi` job waits for your approval of the `pypi` environment.
4. After upload, `pypi-checksums` compares PyPI's files with the release assets and `pypi-verify` installs from PyPI
   on Linux, Windows and macOS.

## 4. After PyPI

1. Download `medtrace_bundle.json` from the GitHub Release (built by the release workflow from the published wheel)
   and upload it, with `playground/index.html` (and `README.md` if changed), to the Hugging Face Space. Open the Space
   and check that it shows the new version and the wheel sha256 listed in the Release's `SHA256SUMS`.
   (The bundle committed in `playground/` has the same files but may show a different sha256: wheel bytes depend on
   the zlib build of the machine that built them.)
2. If the benchmark changed, upload the new data and dataset card to the Hugging Face dataset.
3. Run `python scripts/check_links.py --online` to confirm GitHub, PyPI, Hugging Face and Colab links resolve.

## If something goes wrong

* A version number can never be reused on TestPyPI or PyPI. Fix the problem, bump to the next patch version and
  tag again; delete the failed draft Release and tag.
* A bad release already on PyPI: **yank** it on pypi.org (it stays installable only by exact pin), publish a fixed
  patch release, and describe the problem in the CHANGELOG and a GitHub Security Advisory if verdicts were wrong.
