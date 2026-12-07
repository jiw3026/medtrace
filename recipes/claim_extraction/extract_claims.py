"""Validate LLM-extracted claims (see prompt.md) and convert them to MedTrace claims.

No model is called here and nothing is sent over the network. Bring your own `llm(prompt) -> str` if you want
`extract_with_llm`; otherwise pass the raw JSON text your pipeline already produced to `parse_llm_output`.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional

ALLOWED = {"claim_id", "kind", "concept", "value", "unit", "comparator", "observed_at", "window_start",
           "window_end", "direction", "threshold", "text"}
REQUIRED = {"value": ("concept", "value"), "trend": ("concept", "direction"), "text": ("text",)}


@dataclass
class ExtractionResult:
    claims: List[Dict[str, Any]] = field(default_factory=list)
    unextracted: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)       # problems with the LLM output itself
    rejected: List[Dict[str, Any]] = field(default_factory=list)  # individual claims that were unusable

    @property
    def ok(self) -> bool:
        return not self.errors


def _strip_fences(text: str) -> str:
    m = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
    return m.group(1) if m else text


def parse_llm_output(raw: str, answer: Optional[str] = None, prefix: str = "c") -> ExtractionResult:
    """Parse and validate the extractor's JSON. Never raises on bad model output."""
    res = ExtractionResult()
    if not isinstance(raw, str) or not raw.strip():
        res.errors.append("empty extractor output")
        return res
    try:
        data = json.loads(_strip_fences(raw))
    except json.JSONDecodeError as exc:
        res.errors.append(f"invalid JSON: {exc.msg} (line {exc.lineno})")
        return res
    if not isinstance(data, dict) or not isinstance(data.get("claims"), list):
        res.errors.append("output must be an object with a 'claims' list")
        return res
    res.unextracted = [str(s) for s in data.get("unextracted", []) if isinstance(s, (str, int, float))]
    for i, c in enumerate(data["claims"]):
        if not isinstance(c, dict):
            res.rejected.append({"claim": c, "why": "not an object"})
            continue
        extra = set(c) - ALLOWED
        kind = c.get("kind", "value")
        missing = [k for k in REQUIRED.get(kind, ("?",)) if not c.get(k)]
        why = None
        if kind not in REQUIRED:
            why = f"unknown kind {kind!r}"
        elif missing:
            why = f"missing {', '.join(missing)}"
        elif extra:
            why = f"unexpected fields {sorted(extra)}"
        elif answer is not None and c.get("text") and c["text"] not in answer:
            why = "'text' is not a fragment of the answer (possible hallucinated extraction)"
        elif answer is not None and kind == "value" and str(c.get("value")) not in answer:
            why = "value does not appear verbatim in the answer"
        if why:
            res.rejected.append({"claim": c, "why": why})
            continue
        claim = {k: (str(v) if k in ("value", "threshold") else v) for k, v in c.items()}
        claim["claim_id"] = str(c.get("claim_id") or f"{prefix}{i + 1}")
        res.claims.append(claim)
    return res


def build_prompt(answer: str) -> str:
    return f"Answer to convert:\n<<<\n{answer}\n>>>"


def extract_with_llm(answer: str, llm: Callable[[str], str], system_prompt: str) -> ExtractionResult:
    """Call *your* LLM (any callable) and validate its output."""
    try:
        raw = llm(system_prompt + "\n\n" + build_prompt(answer))
    except Exception as exc:  # the model call is outside MedTrace's control
        r = ExtractionResult()
        r.errors.append(f"LLM call failed: {type(exc).__name__}: {exc}")
        return r
    return parse_llm_output(raw, answer=answer)
