"""Common data schema: claims, evidence records and verification statuses."""

from __future__ import annotations

import math
import numbers
import re
from dataclasses import dataclass, field, fields
from decimal import Decimal, InvalidOperation
from enum import Enum
from typing import Any, Dict, Mapping, Optional, Tuple

__all__ = [
    "Status",
    "Claim",
    "EvidenceRecord",
    "CLAIM_FIELDS",
    "EVIDENCE_FIELDS",
    "parse_number",
    "NumberParseError",
    "is_na",
]


class Status(str, Enum):
    """Verification outcome for one claim.

    * ``SUPPORTED`` - usable evidence agrees with the claim.
    * ``CONTRADICTED`` - usable evidence (or an identity / temporal rule)
      disagrees with the claim.
    * ``INSUFFICIENT_EVIDENCE`` - no usable evidence; the claim is *not*
      considered false.
    * ``CONFLICTING_EVIDENCE`` - the deciding evidence disagrees with itself.
    * ``NOT_VERIFIABLE`` - the claim is malformed, unsupported, ambiguous or
      cannot be compared (e.g. incompatible units).
    """

    SUPPORTED = "SUPPORTED"
    CONTRADICTED = "CONTRADICTED"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"
    CONFLICTING_EVIDENCE = "CONFLICTING_EVIDENCE"
    NOT_VERIFIABLE = "NOT_VERIFIABLE"

    def __str__(self) -> str:  # pragma: no cover - trivial
        return self.value


@dataclass
class Claim:
    """A structured claim extracted from (or produced by) an AI system.

    ``kind``:
        ``"value"`` - concept has value (with optional comparator) at a time.
        ``"trend"`` - concept increased / decreased / was stable over a window.
        ``"text"``  - free text; MedTrace's limited parser tries to convert it,
        otherwise the result is ``NOT_VERIFIABLE``.
    """

    claim_id: Optional[str] = None
    kind: str = "value"
    concept: Optional[str] = None
    code: Optional[str] = None
    value: Any = None
    unit: Optional[str] = None
    comparator: str = "="
    observed_at: Any = None
    window_start: Any = None
    window_end: Any = None
    selector: Optional[str] = None
    direction: Optional[str] = None
    threshold: Any = None
    trend_method: str = "endpoints"
    tolerance_abs: Any = None
    tolerance_rel: Any = None
    patient_id: Any = None
    encounter_id: Any = None
    text: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {f.name: _jsonable(getattr(self, f.name)) for f in fields(self)}


@dataclass
class EvidenceRecord:
    """One clinical observation in MedTrace's common schema.

    Mapping hints for common sources:

    ============== ======================= =========================
    field          MIMIC-IV labevents      typical EHR export
    ============== ======================= =========================
    patient_id     subject_id              MRN / pseudonymous id
    encounter_id   hadm_id                 visit / admission id
    concept        d_labitems.label        test name
    code           itemid                  LOINC / local code
    value          valuenum                numeric result
    unit           valueuom                unit
    measured_at    charttime               collection time
    available_at   storetime               result/verified time
    ============== ======================= =========================
    """

    record_id: Any = None
    patient_id: Any = None
    encounter_id: Any = None
    concept: Optional[str] = None
    code: Optional[str] = None
    value: Any = None
    unit: Optional[str] = None
    measured_at: Any = None
    available_at: Any = None
    source: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {f.name: _jsonable(getattr(self, f.name)) for f in fields(self)}


CLAIM_FIELDS: Tuple[str, ...] = tuple(f.name for f in fields(Claim))
EVIDENCE_FIELDS: Tuple[str, ...] = tuple(f.name for f in fields(EvidenceRecord))


MAX_DEPTH = 20


def is_na(v: Any) -> bool:
    """``True`` for None, NaN, pandas ``NA``/``NaT`` (without importing pandas)."""
    if v is None:
        return True
    if type(v).__name__ in ("NAType", "NaTType"):
        return True
    if isinstance(v, float):
        return v != v
    return False


def safe_str(v: Any, limit: int = 2000) -> str:
    """``str()`` that never raises (deeply nested objects) and is length-limited."""
    try:
        s = str(v)
    except (RecursionError, ValueError, TypeError):
        s = f"<unprintable {type(v).__name__}>"
    return s if len(s) <= limit else s[:limit] + "..."


def _jsonable(v: Any, depth: int = 0) -> Any:
    if v is None or isinstance(v, (str, bool, int)):
        return v
    if isinstance(v, float):
        return v if math.isfinite(v) else str(v)
    if is_na(v):
        return None
    if depth >= MAX_DEPTH:
        return f"<nested {type(v).__name__} truncated>"
    if isinstance(v, Mapping):
        return {safe_str(k, 200): _jsonable(x, depth + 1) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [_jsonable(x, depth + 1) for x in v]
    iso = getattr(v, "isoformat", None)
    if callable(iso):
        try:
            return iso()
        except Exception:  # pragma: no cover
            pass
    return safe_str(v)


# ---------------------------------------------------------------------------
# Numbers
# ---------------------------------------------------------------------------

class NumberParseError(ValueError):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


_NUM_RE = re.compile(r"^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?$")


def parse_number(value: Any) -> Optional[Tuple[float, float]]:
    """Parse a numeric value strictly.

    Returns ``(value, half_ulp)`` where ``half_ulp`` is half of the last
    reported decimal place (``"5.2"`` -> 0.05, ``"140"`` -> 0.5, never coarser than 0.5). Returns
    ``None`` for missing values (None / empty string / NaN). Raises
    :class:`NumberParseError` for non-numeric or non-finite input.

    Strings with thousands separators, comparators (``"<0.01"``) or units are
    rejected rather than guessed.
    """
    if is_na(value):
        return None
    if isinstance(value, bool):
        raise NumberParseError("non_numeric", "boolean is not a number")
    if isinstance(value, str):
        s = value.strip()
        if s == "" or s.lower() in ("nan", "na", "n/a", "null", "none"):
            return None
        if s.lower().lstrip("+-") in ("inf", "infinity"):
            raise NumberParseError("non_finite", "value is infinite")
        if not _NUM_RE.match(s):
            raise NumberParseError("non_numeric", "value is not a plain number")
        text = s
    elif isinstance(value, Decimal):
        if not value.is_finite():
            if value.is_nan():
                return None
            raise NumberParseError("non_finite", "value is infinite")
        text = str(value)
    elif isinstance(value, numbers.Integral):
        try:
            return float(int(value)), 0.5
        except OverflowError:
            raise NumberParseError("non_finite", "integer is too large")
    elif isinstance(value, numbers.Real):
        f = float(value)
        if math.isnan(f):
            return None
        if not math.isfinite(f):
            raise NumberParseError("non_finite", "value is infinite")
        text = repr(f)
    else:
        raise NumberParseError("non_numeric", f"unsupported numeric type {type(value).__name__}")
    try:
        d = Decimal(text)
    except InvalidOperation:  # pragma: no cover - guarded by regex
        raise NumberParseError("non_numeric", "value is not a plain number")
    f = float(d)
    if not math.isfinite(f):
        raise NumberParseError("non_finite", "value overflows a float")
    exp = d.as_tuple().exponent
    if not isinstance(exp, int):  # pragma: no cover
        raise NumberParseError("non_numeric", "invalid number")
    # Positive exponents ("1e2", "1.4E+2") would imply coarse precision (+-50). Written clinical values
    # rarely mean that, so precision is capped at the units digit (conservative: never widens matching).
    exp = min(exp, 0)
    try:
        half_ulp = 0.5 * (10.0 ** exp)
    except OverflowError:  # pragma: no cover - only reachable for zero mantissas, capped above
        raise NumberParseError("non_finite", "precision out of range")
    return f, half_ulp
