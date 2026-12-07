# External usability test protocol (v0.1.x)

Goal: find out whether someone who did not build MedTrace can install it and apply it to **their own** project
from the README alone. Run with 3–5 people (medical-AI researchers or engineers), each on their own machine.
About 60 minutes per person. Use synthetic data or data they are already allowed to use locally; never collect
their patient data.

## Before the session

* Send only the README link (GitHub or PyPI). No walkthrough, no extra explanation.
* Ask them to bring one small artefact from their work: a lab extract they may use locally, or a few AI-generated
  answers about lab values.
* Observer notes timestamps; participants think aloud. Do not help unless they are stuck for more than 5 minutes
  (record every intervention: it is a finding).

## Tasks (record time and outcome for each)

| # | task | success criterion |
|---|---|---|
| T1 | Install MedTrace | `import medtrace` works |
| T2 | Run the synthetic example (CLI or Python) | they open the HTML report |
| T3 | Explain one CONTRADICTED and one INSUFFICIENT_EVIDENCE result in their own words | explanation matches the report's reason |
| T4 | Convert their own records to the schema (or map columns) | `Auditor.index()` reports few or no data issues they cannot explain |
| T5 | Express 3–5 claims from their AI output (by hand, text, or the extraction recipe) | claims verify without schema errors |
| T6 | Verify and decide whether they trust one SUPPORTED result | they check it against "Evidence used" |
| T7 (optional) | Plug MedTrace into their evaluation code (pytest, Promptfoo, DeepEval, notebook) | runs in their pipeline |

## Record sheet (one per participant)

| field | value |
|---|---|
| participant role / environment (OS, Python, notebook or script) | |
| T1 install: success? minutes? errors (exact message) | |
| T2 example: success? minutes to first report | |
| T3 explanation correct? where did they look? | |
| T4 data conversion: minutes; columns renamed; unsupported tests/units encountered | |
| T5 claims: method used; schema errors; minutes | |
| T6 trust: did they check evidence? would they rely on it? why / why not | |
| T7 integration: framework; worked? | |
| interventions by observer (each with reason) | |
| confusing words / docs (quote) | |
| missing features they asked for | |
| bugs found (with reproduction) → GitHub issue links | |
| SUS-style rating 1–5: "I would use this in my project" | |
| one change that would make them use it | |

## After the sessions

* File every bug and every docs gap as a GitHub issue (label `usability-test`), without any patient data.
* Prioritise for v0.1.1: anything that blocked T1–T5 for two or more people.
* Report: completion rate per task, median time to first report (T2) and to own-data verification (T5), list of
  blockers, and the top requested feature.
