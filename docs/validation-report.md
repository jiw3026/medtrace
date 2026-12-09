# MedTrace 0.1.0 — validation report

What has been checked, how, and what each result does and does not show. Everything below was actually executed
unless the row says **not run**. Synthetic and real-data results are reported separately on purpose.

## 1. Summary

| # | check | data | result | what it shows | what it does not show |
|---|---|---|---|---|---|
| 1 | Test suite | synthetic | all pass (from source and from the installed wheel on Python 3.10–3.14, Linux) | the code follows [the rules](rules.md), including malformed input | that the rules fit your clinical use |
| 2 | Mutation check | synthetic | 30/30 injected safety bugs KILLED (baseline required; SURVIVED/INVALID/SKIPPED all fail the check) | the tests catch the bugs that would cause false support | bugs nobody thought of |
| 3 | Unit constants | IUPAC atomic weights, published SI factors | 15/15 agree | conversion factors are correct | which units a lab actually reports |
| 4 | MedTrace-Bench v0.1 | 1,000 synthetic cases | accuracy 1.000, macro-F1 1.000, false support 0/800 | the implementation agrees with **predefined synthetic scenarios under the documented policy** | clinical accuracy; general LLM hallucination detection |
| 5 | MIMIC-layout fixture | synthetic file in the MIMIC-IV `labevents` layout | 900/900 agree with an independent reference; found and fixed 5 unrecognised MIMIC spellings | the MIMIC pipeline (loading, mapping, label/unit spellings) works end to end | anything about real patients |
| 6 | **MIMIC-IV Clinical Database Demo v2.2** | real, de-identified (100 patients) | **not run** — PhysioNet was unreachable from the build environment | — | — |
| 7 | LLM output audit | 20 synthetic patients, real LLM answers, LLM claim extraction | 0 false support among 102 independently re-checked value claims; 3 false alarms (trend over a sub-interval) | the end-to-end pipeline on realistic AI text | performance on other models, prompts or specialties |
| 8 | Playground in a browser | synthetic | 36/36 browser tests pass in Chromium (desktop + 375/320 px phones, EN/KO); every example agrees with CPython | the published page runs the released wheel correctly | **Firefox/WebKit: not run yet** (CI); real phones |
| 9 | Promptfoo CLI / DeepEval | synthetic | DeepEval: run locally. Promptfoo: assertion function tested directly; **CLI run: not run yet** (configured in CI `integrations` job) | the adapters return the expected pass/fail | — |

## 2. Benchmark (MedTrace-Bench v0.1)

* 1,000 cases in 22 subcategories: 200 SUPPORTED, 500 CONTRADICTED, 100 INSUFFICIENT_EVIDENCE,
  100 CONFLICTING_EVIDENCE, 100 NOT_VERIFIABLE. Generator: `benchmark/build_bench.py` (seed 20260301), which does
  not import MedTrace; label invariants are checked by `benchmark/check_bench.py`.
* Results (`benchmark/results/RESULTS.md`): accuracy 1.000, macro-F1 1.000, false support rate 0.000 (0 of the 800
  cases whose expected status is not SUPPORTED), error detection recall 1.000, verification coverage 1.000,
  ~1 ms per case, peak Python allocation 0.87 MB. An independent re-run by the owner reproduced these numbers.
* **Interpretation.** The labelling policy and MedTrace's rules come from the same specification, so 100 % means
  "the implementation is consistent with the documented rules on these scenarios". It is not evidence that the
  rules are clinically right or that MedTrace detects hallucinations in general. While building the benchmark one
  disagreement was found; it was a generator bug (an "outdated value" case whose old and latest values were equal),
  fixed with a new invariant.
* **Definitions.** *False support rate* = cases with expected status ≠ SUPPORTED that were returned SUPPORTED,
  divided by all such cases. *Verification coverage* = among cases the benchmark marks as checkable from structured
  records, the share that received a status other than NOT_VERIFIABLE. It does not mean that every clinical
  statement can be checked: diagnoses, reasoning and recommendations are outside MedTrace's scope.

## 3. Real-world data (MIMIC-IV demo) — pending

`validation/validate_mimic_demo.py` builds an independent reference from the raw `labevents` table (without
MedTrace), generates correct and corrupted claims per category (numeric, unit, temporal leakage, future reference,
patient mismatch, wrong patient record, missing evidence, unsupported claim) and reports concept coverage, unit
coverage, missing `available_at`/`charttime`, agreement per category, false support cases, run time and memory.
It writes aggregate results (`REPORT.md`, `summary.json`) that can be published and a record-level file
(`local_only_mismatches.jsonl`) that must not be shared under the PhysioNet licence.

To run (about 15 MB download, a few seconds of compute):

```bash
wget -r -N -c -np -nH --cut-dirs=3 -P mimic-demo https://physionet.org/files/mimic-iv-demo/2.2/hosp/
python validation/validate_mimic_demo.py --data-dir mimic-demo --out mimic-validation-results --per-category 100
```

Until this has been run and published, no claim about real EHR data is made anywhere in the project.

## 4. LLM output audit (`examples/llm_audit/`)

Synthetic records for 20 patients → answers written by an LLM in a separate session → claims extracted by a second
LLM that saw only the answer and the extraction recipe → MedTrace. 168 claims: 162 SUPPORTED, 3 CONTRADICTED,
1 INSUFFICIENT_EVIDENCE, 2 NOT_VERIFIABLE. All 102 SUPPORTED value claims were confirmed by an independent check.
The 3 CONTRADICTED results were false alarms: sentences such as "fell from 12.4 to 9.4" described a sub-interval but
were extracted as trend claims without a window, so the whole stay was compared. The extraction recipe now asks for
the window; the limitation is documented. Extraction errors and verification errors are counted separately.

## 5. Playground (browser)

See [browser-test-report.md](browser-test-report.md).

## 6. Not yet done

* MIMIC-IV demo run (section 3).
* CI on Windows and macOS, and Firefox/WebKit browser tests — configured, run on the first push to GitHub.
* Promptfoo through its CLI — configured in CI.
* Independent clinical review of the rules and units by a clinician or laboratory specialist.
* Usability sessions with external users (`docs/usability-test-protocol.md`).
