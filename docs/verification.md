# How to check MedTrace's verification yourself

You should not have to take the test counts on trust. Each check below runs on your own machine in a few
minutes and needs nothing but Python.

| question | how to check | what you should see |
|---|---|---|
| Does it install cleanly, with no hidden dependencies? | `python scripts/verify_install.py dist/medtrace-*.whl` | `INSTALL VERIFICATION PASSED`, only `medtrace` and `pip` installed |
| Do the tests pass on *my* machine? | `pip install -e ".[test]" && pytest` | all passed |
| Are the verdicts clinically sensible? | read [validation-cases.md](validation-cases.md); rerun with `python scripts/validation_cases.py` | every row matches what you would expect as a reviewer; disagree with a row → open an issue |
| Would the tests notice if a safety rule broke? | `python scripts/mutation_check.py` | each deliberately broken rule (as_of filter, patient filter, unit constants, conflict detection …) is `KILLED` |
| Does it behave on my own data? | run `medtrace verify` on a small extract you know well, open the HTML report, and check a few `SUPPORTED` results by hand against the source records shown under "Evidence used" | the records, times and converted values match your source |
| Does it touch the network? | run it with networking disabled (airplane mode / container without network) | identical results |

## What the evidence does and does not show

* **Tests and mutation checks** show the code does what the rules in [rules.md](rules.md) say, including in
  edge cases. They cannot show the rules are the right rules for your use case — that is what the validation
  cases and your own spot checks are for.
* **Independent audits** (see the release notes) were done by reviewers that had not written the code, but
  they are AI reviewers. Human review of `validation-cases.md`, `rules.md` and the unit constants by a
  clinician or pharmacist is the most valuable additional check.
* **CI** (GitHub Actions) repeats the tests on Linux, Windows and macOS with Python 3.10–3.14 on machines
  you do not control, so a green badge is evidence that does not depend on the developer's environment.
