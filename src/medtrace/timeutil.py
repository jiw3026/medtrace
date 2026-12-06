"""Strict, portable timestamp parsing.

All timestamps are converted to timezone-aware UTC ``datetime`` objects.

* Naive timestamps (no offset) are rejected unless an ``assume_timezone`` is
  supplied. Silent local-time assumptions are a common source of temporal
  leakage bugs.
* Date-only values (``2026-01-01``) are rejected because their precision is
  ambiguous (start of day? end of day?).
* Numbers (epoch seconds vs milliseconds) are rejected as ambiguous.
"""

from __future__ import annotations

import math
import re
from datetime import date, datetime, timedelta, timezone, tzinfo
from typing import Any, Optional, Tuple

__all__ = ["TimeParseError", "parse_timestamp", "resolve_timezone", "to_iso"]


class TimeParseError(ValueError):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


_ISO_RE = re.compile(
    r"^(?P<y>\d{4})-(?P<mo>\d{2})-(?P<d>\d{2})"
    r"[Tt ](?P<h>\d{2}):(?P<mi>\d{2})"
    r"(?::(?P<s>\d{2})(?:[.,](?P<frac>\d{1,9}))?)?"
    r"\s*(?P<tz>[Zz]|[+-]\d{2}(?::?\d{2})?)?$"
)
_DATE_ONLY_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_OFFSET_RE = re.compile(r"^(?:UTC|GMT)?\s*([+-])(\d{2}):?(\d{2})$", re.IGNORECASE)


def resolve_timezone(name: Optional[str]) -> Optional[tzinfo]:
    """Resolve ``"UTC"``, ``"+09:00"`` or an IANA name (e.g. ``"Asia/Seoul"``)."""
    if name is None:
        return None
    if isinstance(name, tzinfo):
        return name
    s = str(name).strip()
    if s.upper() in ("UTC", "Z", "GMT", "ETC/UTC"):
        return timezone.utc
    m = _OFFSET_RE.match(s)
    if m:
        sign = 1 if m.group(1) == "+" else -1
        hours, minutes = int(m.group(2)), int(m.group(3))
        if hours > 23 or minutes > 59:
            raise TimeParseError("invalid_timezone", f"invalid UTC offset {name!r}")
        return timezone(sign * timedelta(hours=hours, minutes=minutes))
    try:
        from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
    except ImportError:  # pragma: no cover
        raise TimeParseError("invalid_timezone", "zoneinfo is not available")
    try:
        return ZoneInfo(s)
    except (ZoneInfoNotFoundError, ValueError):
        raise TimeParseError(
            "invalid_timezone",
            f"unknown time zone {name!r} (on Windows install the 'tzdata' package: "
            "pip install medtrace[tz])",
        )


def _attach(dt: datetime, assume_tz: Optional[tzinfo]) -> datetime:
    if dt.tzinfo is None or dt.tzinfo.utcoffset(dt) is None:
        if assume_tz is None:
            raise TimeParseError(
                "naive_timestamp",
                "timestamp has no UTC offset; add one (e.g. 'Z' or '+09:00') or set assume_timezone",
            )
        dt = dt.replace(tzinfo=assume_tz)
    try:
        return dt.astimezone(timezone.utc)
    except (OverflowError, ValueError):
        raise TimeParseError("invalid_timestamp", "timestamp is out of the supported range") from None


def parse_timestamp(value: Any, assume_tz: Optional[tzinfo] = None) -> Optional[datetime]:
    """Parse ``value`` to an aware UTC datetime.

    Returns ``None`` for missing values (``None``, empty string, NaN/NaT).
    Raises :class:`TimeParseError` for anything present but unusable.
    """
    if value is None:
        return None
    # NaN / NaT / pandas missing values are not equal to themselves.
    try:
        if value != value:  # noqa: PLR0124
            return None
    except Exception:  # pragma: no cover - exotic objects
        pass
    if isinstance(value, bool):
        raise TimeParseError("invalid_timestamp", "boolean is not a timestamp")
    if isinstance(value, datetime):
        return _attach(value, assume_tz)
    if isinstance(value, date):
        raise TimeParseError("date_only", "date without time is ambiguous; provide a full timestamp")
    if isinstance(value, (int, float)):
        if isinstance(value, float) and not math.isfinite(value):
            return None
        raise TimeParseError("ambiguous_numeric_timestamp",
                             "numeric timestamps are ambiguous (seconds vs milliseconds); use ISO 8601")
    if not isinstance(value, str):
        # pandas / numpy objects exposing to_pydatetime
        conv = getattr(value, "to_pydatetime", None)
        if callable(conv):
            return parse_timestamp(conv(), assume_tz)
        raise TimeParseError("invalid_timestamp", f"unsupported timestamp type {type(value).__name__}")
    s = value.strip()
    if s == "" or s.lower() in ("nan", "nat", "none", "null"):
        return None
    if _DATE_ONLY_RE.match(s):
        raise TimeParseError("date_only", "date without time is ambiguous; provide a full timestamp")
    m = _ISO_RE.match(s)
    if not m:
        raise TimeParseError("invalid_timestamp", "timestamp is not ISO 8601 (YYYY-MM-DDTHH:MM[:SS][offset])")
    frac = m.group("frac") or ""
    micro = int((frac + "000000")[:6]) if frac else 0
    try:
        dt = datetime(int(m.group("y")), int(m.group("mo")), int(m.group("d")),
                      int(m.group("h")), int(m.group("mi")), int(m.group("s") or 0), micro)
    except ValueError as exc:
        raise TimeParseError("invalid_timestamp", f"invalid date/time: {exc}") from None
    tz = m.group("tz")
    if tz:
        if tz in ("Z", "z"):
            tzi: tzinfo = timezone.utc
        else:
            sign = 1 if tz[0] == "+" else -1
            digits = tz[1:].replace(":", "")
            hh = int(digits[:2])
            mm = int(digits[2:4]) if len(digits) > 2 else 0
            if hh > 23 or mm > 59:
                raise TimeParseError("invalid_timestamp", "invalid UTC offset")
            tzi = timezone(sign * timedelta(hours=hh, minutes=mm))
        dt = dt.replace(tzinfo=tzi)
    return _attach(dt, assume_tz)


def to_iso(dt: Optional[datetime]) -> Optional[str]:
    if dt is None:
        return None
    return dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def parse_duration_minutes(value: Any) -> Tuple[Optional[timedelta], Optional[str]]:
    """Parse a non-negative number of minutes."""
    if value is None or value == "":
        return None, None
    try:
        f = float(value)
    except (TypeError, ValueError):
        return None, "invalid_duration"
    if not math.isfinite(f) or f < 0:
        return None, "invalid_duration"
    return timedelta(minutes=f), None
