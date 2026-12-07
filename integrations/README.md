# Integrations

MedTrace can act as a deterministic, offline **medical evidence check inside evaluation frameworks you already
use**. These adapters are examples (copy them into your project); they are not part of the `medtrace` package,
which stays dependency-free.

| framework | file | how |
|---|---|---|
| [Promptfoo](https://www.promptfoo.dev/) | `promptfoo/medtrace_assert.py` | Python assertion (`type: python`) returning pass/score/reason |
| [DeepEval](https://github.com/confident-ai/deepeval) | `deepeval/medtrace_metric.py` | custom `BaseMetric` (no LLM judge needed) |
| anything else | `medtrace_eval_core.py` | `verify_answer(answer, records, patient_id, as_of)` → pass/score/reason/results |

The model output can be plain text (parsed with MedTrace's deliberately limited parser; unparseable sentences are
`NOT_VERIFIABLE`, never "verified") or JSON `{"claims": [...]}` produced by an extraction step
(see `recipes/claim_extraction/`). By default an answer fails if any claim is `CONTRADICTED` or
`CONFLICTING_EVIDENCE`.

```bash
cd integrations/promptfoo && npx promptfoo@latest eval      # echo provider: runs without API keys
cd integrations/deepeval && python example.py
```
