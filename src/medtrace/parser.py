"""Deliberately limited free-text claim parser.

Only short, single-fact English sentences are supported, for example::

    "Potassium is 5.8 mmol/L"
    "The latest creatinine was 1.4 mg/dL"
    "Lactate above 2 mmol/L"
    "Creatinine increased"
    "WBC is decreasing"

The whole sentence must match a pattern. Anything else - negation, hedging,
several facts, "from X to Y", unknown concepts or units - is *rejected* and
reported as NOT_VERIFIABLE. The parser never returns a partial interpretation.
"""

from __future__ import annotations

import re
from typing import List, Optional, Tuple

from .concepts import ConceptRegistry
from .schema import Claim
from .units import UnitError, parse_unit

__all__ = ["parse_claim_text", "split_sentences"]

_NEGATION = re.compile(r"(\b(not|no|never|without|denies|negative)\b|n't\b)", re.IGNORECASE)
_BAD_OPERATORS = re.compile(r"=>|=<|<>|!=|=\s*[<>]")
_PREFIX = r"(?:(?:the|a|patient'?s|his|her|their|latest|current|most\s+recent|last|recent)\s+)*"
_VERB = r"(?:\s+(?:level|value|count|result))?(?:\s*(?:is|was|of|=|:|at|measured\s+at|came\s+back\s+at|reading\s+of))?"
_CMP = (r"(?:(?P<cmp>>=|<=|>|<|≥|≤|above|below|over|under|greater\s+than|less\s+than|"
        r"more\s+than|higher\s+than|lower\s+than)\s*)?")
_NUM = r"(?P<num>[+-]?(?:\d+(?:\.\d+)?|\.\d+))"
_UNIT = r"(?:\s*(?P<unit>[^\s,;]+(?:\s?(?:hg|h2o))?))?"
_DIRS = {
    "increased": "increasing", "increasing": "increasing", "rising": "increasing", "rose": "increasing",
    "risen": "increasing", "went up": "increasing", "trending up": "increasing", "has increased": "increasing",
    "decreased": "decreasing", "decreasing": "decreasing", "falling": "decreasing", "fell": "decreasing",
    "fallen": "decreasing", "dropped": "decreasing", "declined": "decreasing", "declining": "decreasing",
    "went down": "decreasing", "trending down": "decreasing", "has decreased": "decreasing",
}
_CMP_MAP = {
    ">": ">", "<": "<", ">=": ">=", "<=": "<=", "≥": ">=", "≤": "<=",
    "above": ">", "over": ">", "greater than": ">", "more than": ">", "higher than": ">",
    "below": "<", "under": "<", "less than": "<", "lower than": "<",
}


def split_sentences(text: str) -> List[str]:
    """Split on sentence punctuation without breaking decimals (``5.2``)."""
    parts = re.split(r"(?<!\d)\.(?!\d)|\.(?=\s|$)|[;\n!?]+", text)
    return [p.strip() for p in parts if p and p.strip()]


def _concept_alt(registry: ConceptRegistry) -> str:
    names = registry.alias_names()
    return "|".join(re.escape(n).replace(r"\ ", r"[\s_-]+") for n in names)


def parse_claim_text(text: str, registry: Optional[ConceptRegistry] = None
                     ) -> Tuple[Optional[Claim], str]:
    """Parse one sentence. Returns ``(claim, "")`` or ``(None, reason)``."""
    registry = registry or ConceptRegistry()
    if not isinstance(text, str) or not text.strip():
        return None, "empty text"
    s = re.sub(r"\s+", " ", text.strip()).rstrip(".").strip()
    if len(split_sentences(s)) > 1:
        return None, "more than one sentence"
    if _NEGATION.search(s):
        return None, "negation is not supported"
    if _BAD_OPERATORS.search(s):
        return None, "ambiguous comparison operator"
    if len(s) > 200:
        return None, "sentence too long"
    alt = _concept_alt(registry)
    value_re = re.compile(rf"^{_PREFIX}(?P<concept>{alt}){_VERB}\s*{_CMP}{_NUM}{_UNIT}$", re.IGNORECASE)
    dir_alt = "|".join(sorted((re.escape(d).replace(r"\ ", r"\s+") for d in _DIRS), key=len, reverse=True))
    trend_re = re.compile(
        rf"^{_PREFIX}(?P<concept>{alt})(?:\s+(?:level|value|count))?\s+(?:is\s+|was\s+|has\s+|have\s+)?"
        rf"(?P<dir>{dir_alt})$", re.IGNORECASE)
    m = value_re.match(s)
    if m:
        unit = m.group("unit")
        if unit is not None:
            try:
                parse_unit(unit)
            except UnitError:
                return None, f"unrecognised unit {unit!r}"
        cmp_raw = (m.group("cmp") or "").lower()
        cmp = _CMP_MAP.get(re.sub(r"\s+", " ", cmp_raw), "=") if cmp_raw else "="
        concept = registry.lookup(m.group("concept"))
        if concept is None:  # pragma: no cover - alternation only contains registered names
            return None, "unknown concept"
        return Claim(kind="value", concept=concept.id, value=m.group("num"), unit=unit,
                     comparator=cmp, text=text), ""
    m = trend_re.match(s)
    if m:
        concept = registry.lookup(m.group("concept"))
        if concept is None:  # pragma: no cover
            return None, "unknown concept"
        d = _DIRS[re.sub(r"\s+", " ", m.group("dir").lower())]
        return Claim(kind="trend", concept=concept.id, direction=d, text=text), ""
    return None, "sentence does not match a supported pattern"
