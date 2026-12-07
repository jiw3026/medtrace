"""DeepEval custom metric backed by MedTrace (no LLM judge; deterministic, offline).

    from medtrace_metric import MedTraceMetric
    metric = MedTraceMetric(records=records, patient_id="P001", as_of="2026-01-01T12:00:00Z")
    test_case = LLMTestCase(input="Summarise the labs", actual_output=answer)
    metric.measure(test_case); print(metric.score, metric.reason)

Per-case records can also be passed in `test_case.metadata = {"records": ..., "patient_id": ..., "as_of": ...}`.
"""
import os
import sys

from deepeval.metrics import BaseMetric
from deepeval.test_case import LLMTestCase

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from medtrace_eval_core import DEFAULT_FAIL_ON, verify_answer  # noqa: E402


class MedTraceMetric(BaseMetric):
    def __init__(self, records=None, patient_id=None, as_of=None, encounter_id=None, threshold=1.0,
                 fail_on=DEFAULT_FAIL_ON):
        self.records, self.patient_id, self.as_of, self.encounter_id = records, patient_id, as_of, encounter_id
        self.threshold = threshold
        self.fail_on = tuple(fail_on)
        self.include_reason = True
        self.async_mode = False
        self.evaluation_model = "MedTrace (rule-based, offline)"

    def measure(self, test_case: LLMTestCase, *args, **kwargs) -> float:
        md = test_case.metadata or {}
        res = verify_answer(test_case.actual_output or "", md.get("records", self.records),
                            md.get("patient_id", self.patient_id), as_of=md.get("as_of", self.as_of),
                            encounter_id=md.get("encounter_id", self.encounter_id), fail_on=self.fail_on)
        self.details = res
        # score 1.0 only when nothing failed; otherwise the supported fraction (always < threshold=1.0)
        self.score = 1.0 if res["pass"] else min(res["score"], 0.99)
        self.reason = res["reason"]
        self.success = self.score >= self.threshold
        return self.score

    async def a_measure(self, test_case: LLMTestCase, *args, **kwargs) -> float:
        return self.measure(test_case)

    def is_successful(self) -> bool:
        return bool(self.success)

    @property
    def __name__(self):
        return "MedTrace evidence consistency"
