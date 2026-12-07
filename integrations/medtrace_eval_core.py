"""Shared helper for evaluation-framework integrations (Promptfoo, DeepEval, ...).

verify_answer(answer, records, patient_id, as_of) -> dict with pass/score/reason/results.

`answer` may be
  * JSON with {"claims": [...]} (recommended: ask your model, or an extractor, for structured claims), or
  * plain text: split into sentences and parsed with MedTrace's limited parser; sentences that cannot be parsed
    are reported as NOT_VERIFIABLE and never counted as verified.
Copy this file next to your evaluation config; it depends only on `medtrace`.
"""
from __future__ import annotations

import json
from typing import Any, Dict, Iterable, List, Optional, Sequence

from medtrace import Auditor, split_sentences

DEFAULT_FAIL_ON = ("CONTRADICTED", "CONFLICTING_EVIDENCE")


def _claims_from_answer(answer: str) -> List[Any]:
    text = (answer or "").strip()
    if text.startswith("{") or text.startswith("```"):
        body = text.strip("`")
        body = body[4:] if body.lower().startswith("json") else body
        try:
            data = json.loads(body)
            if isinstance(data, dict) and isinstance(data.get("claims"), list):
                return data["claims"]
        except json.JSONDecodeError:
            pass
    return [{"kind": "text", "text": s} for s in split_sentences(text)]


def _records(value: Any) -> List[Dict[str, Any]]:
    if isinstance(value, str):
        value = json.loads(value)
    if isinstance(value, dict):
        value = value.get("evidence") or value.get("records") or []
    return list(value or [])


def verify_answer(answer: str, records: Any, patient_id: Any, as_of: Optional[str] = None,
                  encounter_id: Any = None, fail_on: Sequence[str] = DEFAULT_FAIL_ON,
                  min_supported_fraction: float = 0.0, auditor: Optional[Auditor] = None) -> Dict[str, Any]:
    claims = _claims_from_answer(answer)
    report = (auditor or Auditor()).verify(claims, _records(records), patient_id=patient_id,
                                           encounter_id=encounter_id, as_of=as_of)
    counts = report.counts()
    n = len(report)
    supported = counts["SUPPORTED"] / n if n else 0.0
    failing = [r for r in report if r.status.value in set(fail_on)]
    # nothing verified is not a pass: an answer must contain at least one SUPPORTED claim
    passed = n > 0 and not failing and counts["SUPPORTED"] > 0 and supported >= min_supported_fraction
    if n == 0:
        reason = "no checkable claims found in the answer"
    elif not failing and counts["SUPPORTED"] == 0:
        reason = "no claim could be verified (" + ", ".join(f"{k}={v}" for k, v in counts.items() if v) + ")"
    elif failing:
        reason = "; ".join(f"{r.status.value}: {r.claim.get('text') or r.claim.get('concept')} ({r.reason})"
                           for r in failing[:5])
    else:
        reason = f"{counts['SUPPORTED']}/{n} claims supported; " + ", ".join(f"{k}={v}" for k, v in counts.items() if v)
    return {"pass": passed, "score": round(supported, 4), "reason": reason, "counts": counts,
            "results": [r.to_dict() for r in report]}


def summarize(results: Iterable[Dict[str, Any]]) -> Dict[str, int]:
    total: Dict[str, int] = {}
    for r in results:
        for k, v in r["counts"].items():
            total[k] = total.get(k, 0) + v
    return total
