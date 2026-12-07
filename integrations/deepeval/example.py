"""Run: python example.py  (requires `pip install deepeval medtrace`; no API key needed)."""
import json
import os

from deepeval.test_case import LLMTestCase
from medtrace_metric import MedTraceMetric

here = os.path.dirname(os.path.abspath(__file__))
records = json.load(open(os.path.join(here, "..", "promptfoo", "records.json"), encoding="utf-8"))
metric = MedTraceMetric(records=records, patient_id="P001", as_of="2026-01-01T12:00:00Z")
for answer in ["Potassium is 5.8 mmol/L. Creatinine increased.", "Potassium is 8.5 mmol/L."]:
    metric.measure(LLMTestCase(input="Summarise the labs", actual_output=answer))
    print(f"{metric.score:.2f} {'PASS' if metric.is_successful() else 'FAIL'}  {answer}  ->  {metric.reason}")
