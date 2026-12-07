"""Promptfoo Python assertion backed by MedTrace.

promptfooconfig.yaml:
    assert:
      - type: python
        value: file://medtrace_assert.py
        config: {fail_on: ["CONTRADICTED", "CONFLICTING_EVIDENCE"]}

Test variables used: `records` (JSON list or file://records.json), `patient_id`, `as_of`, optional `encounter_id`.
Returns a GradingResult dict (pass / score / reason).
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from medtrace_eval_core import DEFAULT_FAIL_ON, verify_answer  # noqa: E402


def get_assert(output, context):
    v = context.get("vars", {})
    cfg = context.get("config", {}) or {}
    res = verify_answer(output, v.get("records"), v.get("patient_id"), as_of=v.get("as_of"),
                        encounter_id=v.get("encounter_id"), fail_on=cfg.get("fail_on", DEFAULT_FAIL_ON),
                        min_supported_fraction=float(cfg.get("min_supported_fraction", 0.0)))
    return {"pass": res["pass"], "score": res["score"], "reason": res["reason"]}
