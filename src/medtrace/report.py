"""Verification results and report rendering (text, JSON, CSV, HTML)."""

from __future__ import annotations

import csv
import html
import io
import json
import math
import os
import sys
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional, Sequence, Union

from .schema import Status, safe_str

__all__ = ["VerificationResult", "Report", "DISCLAIMER"]

DISCLAIMER = (
    "MedTrace checks whether AI-generated statements are consistent with the supplied records. "
    "It does not assess clinical correctness, medical appropriateness or patient safety, and it is "
    "not a medical device. A SUPPORTED status only means the supplied records agree with the claim "
    "under the rules listed."
)

PathLike = Union[str, "os.PathLike[str]"]


@dataclass
class VerificationResult:
    """Outcome of verifying one claim.

    Attributes:
        claim_id: id of the claim.
        status: :class:`~medtrace.schema.Status`.
        rule: id of the rule that decided the status.
        reason: human readable explanation.
        claim: normalised claim as verified.
        checks: every rule evaluated, in order (rule, outcome, message).
        evidence_used: provenance of the records that decided the status.
        excluded: records not used, grouped by reason (count + ids).
        flags: diagnostic flags (e.g. ``POSSIBLE_PATIENT_MIXUP``).
        details: rule specific details (windows, values, trend series ...).
    """

    claim_id: str
    status: Status
    rule: str
    reason: str
    claim: Dict[str, Any]
    checks: List[Dict[str, Any]] = field(default_factory=list)
    evidence_used: List[Dict[str, Any]] = field(default_factory=list)
    excluded: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    flags: List[str] = field(default_factory=list)
    details: Dict[str, Any] = field(default_factory=dict)

    @property
    def rules_applied(self) -> List[str]:
        seen: List[str] = []
        for c in self.checks:
            if c["rule"] not in seen:
                seen.append(c["rule"])
        return seen

    def to_dict(self) -> Dict[str, Any]:
        return _clean({
            "claim_id": self.claim_id,
            "status": self.status.value,
            "rule": self.rule,
            "reason": self.reason,
            "flags": self.flags,
            "rules_applied": self.rules_applied,
            "claim": self.claim,
            "checks": self.checks,
            "evidence_used": self.evidence_used,
            "excluded": self.excluded,
            "details": self.details,
        })


def _clean(o: Any, depth: int = 0) -> Any:
    """Make an object strictly JSON serialisable (no NaN / Infinity, bounded depth)."""
    if depth > 60:
        return "<nested value truncated>"
    if isinstance(o, dict):
        return {safe_str(k, 200): _clean(v, depth + 1) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_clean(v, depth + 1) for v in o]
    if isinstance(o, float):
        return o if math.isfinite(o) else str(o)
    if o is None or isinstance(o, (str, int, bool)):
        return o
    if hasattr(o, "value") and isinstance(o.value, str):  # enums
        return o.value
    iso = getattr(o, "isoformat", None)
    if callable(iso):
        return iso()
    return safe_str(o)


class Report:
    """Collection of :class:`VerificationResult` plus run metadata."""

    def __init__(self, results: Sequence[VerificationResult], metadata: Dict[str, Any],
                 data_issues: Optional[Dict[str, Any]] = None) -> None:
        self.results: List[VerificationResult] = list(results)
        self.metadata = metadata
        self.data_issues = data_issues or {"counts": {}, "items": [], "truncated": False}

    # -- container behaviour ---------------------------------------------
    def __iter__(self) -> Iterator[VerificationResult]:
        return iter(self.results)

    def __len__(self) -> int:
        return len(self.results)

    def __getitem__(self, key: Union[int, str]) -> VerificationResult:
        if isinstance(key, int):
            return self.results[key]
        for r in self.results:
            if r.claim_id == key:
                return r
        raise KeyError(key)

    def __repr__(self) -> str:
        return f"Report({self.counts()})"

    def counts(self) -> Dict[str, int]:
        c = Counter(r.status.value for r in self.results)
        return {s.value: c.get(s.value, 0) for s in Status}

    def by_status(self, status: Union[Status, str]) -> List[VerificationResult]:
        s = Status(status) if not isinstance(status, Status) else status
        return [r for r in self.results if r.status == s]

    @property
    def all_supported(self) -> bool:
        return bool(self.results) and all(r.status == Status.SUPPORTED for r in self.results)

    # -- text ------------------------------------------------------------------
    def summary(self, print_output: bool = True, max_reason: int = 160) -> str:
        """Plain-text summary. Control characters in claim ids / reasons are escaped
        so that untrusted AI output cannot forge lines or send terminal escapes."""
        m = self.metadata
        lines = [
            f"MedTrace {m.get('medtrace_version', '')} verification report",
            f"patient: {_term(m.get('patient_id') or '(per claim)')}   "
            f"encounter: {_term(m.get('encounter_id') or '-')}   "
            f"as_of: {m.get('as_of') or '-'}",
            f"claims: {len(self.results)}   evidence records: {m.get('n_evidence_records', 0)}",
            "",
        ]
        for status, n in self.counts().items():
            lines.append(f"  {status:<22} {n}")
        lines.append("")
        for r in self.results:
            reason = _term(r.reason)
            reason = reason if len(reason) <= max_reason else reason[: max_reason - 3] + "..."
            lines.append(f"[{r.status.value}] {_term(r.claim_id)}: {reason}")
            if r.flags:
                lines.append(f"    flags: {', '.join(r.flags)}")
        for w in m.get("warnings", []):
            lines.append(f"warning: {_term(w)}")
        if self.data_issues.get("counts"):
            lines.append("data issues: " + ", ".join(f"{k}={v}" for k, v in self.data_issues["counts"].items()))
        text = "\n".join(lines)
        if print_output:
            _print_safe(text)
        return text

    # -- serialisation ---------------------------------------------------------
    def to_dict(self) -> Dict[str, Any]:
        return _clean({
            "metadata": self.metadata,
            "disclaimer": DISCLAIMER,
            "counts": self.counts(),
            "results": [r.to_dict() for r in self.results],
            "data_issues": self.data_issues,
        })

    def to_json(self, path: Optional[PathLike] = None, indent: int = 2) -> str:
        text = json.dumps(self.to_dict(), indent=indent, ensure_ascii=False, allow_nan=False)
        if path is not None:
            _write(path, text)
        return text

    def to_csv(self, path: Optional[PathLike] = None) -> str:
        buf = io.StringIO()
        w = csv.writer(buf, lineterminator="\n")
        w.writerow(["claim_id", "status", "rule", "reason", "flags", "evidence_record_ids",
                    "evidence_sources", "excluded_counts"])
        for r in self.results:
            w.writerow([
                _csv_safe(r.claim_id), r.status.value, r.rule, _csv_safe(r.reason), ";".join(r.flags),
                _csv_safe(";".join(str(e.get("record_id")) for e in r.evidence_used)),
                _csv_safe(";".join(sorted({str(e.get("source")) for e in r.evidence_used if e.get("source")}))),
                ";".join(f"{k}={v['count']}" for k, v in r.excluded.items()),
            ])
        text = buf.getvalue()
        if path is not None:
            _write(path, text, newline="", encoding="utf-8-sig")  # BOM: Excel on Windows reads UTF-8 correctly
        return text

    def to_html(self, path: Optional[PathLike] = None, title: str = "MedTrace verification report") -> str:
        text = _render_html(self, title)
        if path is not None:
            _write(path, text)
        return text


def _term(v: Any) -> str:
    """Escape control characters (newlines, ANSI/OSC escapes ...) for terminal/log output."""
    s = "" if v is None else str(v)
    if s.isprintable():
        return s
    return "".join(ch if ch.isprintable() else ch.encode("unicode_escape").decode("ascii") for ch in s)


def _print_safe(text: str) -> None:
    """Print even when the console encoding (e.g. cp1252 on Windows) cannot represent the text."""
    stream = sys.stdout
    try:
        print(text, file=stream)
    except UnicodeEncodeError:
        enc = getattr(stream, "encoding", None) or "ascii"
        print(text.encode(enc, errors="backslashreplace").decode(enc, errors="replace"), file=stream)


def _csv_safe(v: Any) -> str:
    """Neutralise spreadsheet formula injection (=, +, -, @ prefixes)."""
    s = "" if v is None else str(v)
    if s and s[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + s
    return s


def _write(path: PathLike, text: str, newline: Optional[str] = None, encoding: str = "utf-8") -> None:
    p = Path(path)
    if p.parent and not p.parent.exists():
        p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "w", encoding=encoding, newline=newline) as fh:
        fh.write(text)


_STATUS_COLORS = {
    "SUPPORTED": "#1b7f3b",
    "CONTRADICTED": "#b3261e",
    "INSUFFICIENT_EVIDENCE": "#7a6300",
    "CONFLICTING_EVIDENCE": "#8a3ffc",
    "NOT_VERIFIABLE": "#555555",
}


def _e(v: Any) -> str:
    return html.escape("" if v is None else str(v), quote=True)


def _render_html(report: Report, title: str) -> str:
    m = report.metadata
    counts = report.counts()
    out: List[str] = []
    a = out.append
    a("<!DOCTYPE html><html lang=\"en\"><head><meta charset=\"utf-8\">")
    a("<meta http-equiv=\"Content-Security-Policy\" content=\"default-src 'none'; style-src 'unsafe-inline'\">")
    a(f"<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\"><title>{_e(title)}</title>")
    a("<style>body{font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif;margin:2rem;color:#1d1d1f;"
      "max-width:1200px}h1{font-size:1.4rem}table{border-collapse:collapse;width:100%;margin:.5rem 0}"
      "th,td{border:1px solid #ddd;padding:.35rem .5rem;text-align:left;vertical-align:top;font-size:.85rem}"
      "th{background:#f5f5f7}.badge{color:#fff;border-radius:4px;padding:.1rem .4rem;font-size:.75rem;"
      "font-weight:600;white-space:nowrap}.disclaimer{background:#fff8e1;border-left:4px solid #f0b400;"
      "padding:.6rem .8rem;font-size:.85rem}details{margin:.6rem 0;border:1px solid #e3e3e3;border-radius:6px;"
      "padding:.4rem .7rem}summary{cursor:pointer}code{font-size:.8rem;background:#f5f5f7;padding:0 .2rem}"
      ".muted{color:#666;font-size:.8rem}.flag{background:#eee;border-radius:3px;padding:0 .3rem;"
      "margin-right:.3rem;font-size:.75rem}</style></head><body>")
    a(f"<h1>{_e(title)}</h1>")
    a(f"<p class=\"disclaimer\">{_e(DISCLAIMER)}</p>")
    a("<table><tr><th>MedTrace version</th><td>" + _e(m.get("medtrace_version")) + "</td>"
      "<th>Generated at</th><td>" + _e(m.get("generated_at")) + "</td></tr>"
      "<tr><th>Patient</th><td>" + _e(m.get("patient_id") or "(per claim)") + "</td>"
      "<th>Encounter</th><td>" + _e(m.get("encounter_id") or "-") + "</td></tr>"
      "<tr><th>As of</th><td>" + _e(m.get("as_of") or "-") + "</td>"
      "<th>Evidence records</th><td>" + _e(m.get("n_evidence_records")) + "</td></tr></table>")
    a("<table><tr>" + "".join(f"<th>{_e(k)}</th>" for k in counts) + "</tr><tr>"
      + "".join(f"<td>{_e(v)}</td>" for v in counts.values()) + "</tr></table>")
    for w in m.get("warnings", []):
        a(f"<p class=\"muted\">warning: {_e(w)}</p>")
    a("<h2>Results</h2><table><tr><th>Claim</th><th>Status</th><th>Rule</th><th>Reason</th><th>Flags</th></tr>")
    for r in report.results:
        color = _STATUS_COLORS.get(r.status.value, "#555")
        a(f"<tr><td><a href=\"#c-{_e(_anchor(r.claim_id))}\">{_e(r.claim_id)}</a></td>"
          f"<td><span class=\"badge\" style=\"background:{color}\">{_e(r.status.value)}</span></td>"
          f"<td><code>{_e(r.rule)}</code></td><td>{_e(r.reason)}</td>"
          f"<td>{''.join(f'<span class=flag>{_e(f)}</span>' for f in r.flags)}</td></tr>")
    a("</table><h2>Details</h2>")
    for r in report.results:
        a(f"<details id=\"c-{_e(_anchor(r.claim_id))}\"><summary><b>{_e(r.claim_id)}</b> &mdash; "
          f"{_e(r.status.value)} <span class=\"muted\">({_e(r.rule)})</span></summary>")
        claim_view = {k: v for k, v in r.claim.items() if v not in (None, {}, [], "")}
        a("<h4>Claim</h4>" + _kv_table(claim_view))
        a("<h4>Checks</h4><table><tr><th>Rule</th><th>Outcome</th><th>Message</th></tr>")
        for c in r.checks:
            a(f"<tr><td><code>{_e(c.get('rule'))}</code></td><td>{_e(c.get('outcome'))}</td>"
              f"<td>{_e(c.get('message'))}</td></tr>")
        a("</table>")
        if r.evidence_used:
            cols = ["record_id", "source", "patient_id", "encounter_id", "concept", "value", "unit",
                    "compared_value", "compared_unit", "measured_at", "available_at"]
            a("<h4>Evidence used</h4><table><tr>" + "".join(f"<th>{_e(c)}</th>" for c in cols) + "</tr>")
            for ev in r.evidence_used:
                a("<tr>" + "".join(f"<td>{_e(ev.get(c))}</td>" for c in cols) + "</tr>")
            a("</table>")
        if r.excluded:
            a("<h4>Excluded records</h4><table><tr><th>Reason</th><th>Count</th><th>Record ids (first)</th></tr>")
            for k, v in r.excluded.items():
                a(f"<tr><td>{_e(k)}</td><td>{_e(v.get('count'))}</td>"
                  f"<td>{_e(', '.join(str(x) for x in v.get('record_ids', [])))}</td></tr>")
            a("</table>")
        if r.details:
            a("<h4>Details</h4><pre>" + _e(json.dumps(_clean(r.details), indent=2, ensure_ascii=False)) + "</pre>")
        a("</details>")
    if report.data_issues.get("counts"):
        a("<h2>Data issues</h2>" + _kv_table(report.data_issues["counts"]))
    a("<p class=\"muted\">Generated locally by MedTrace. No data leaves this machine.</p></body></html>")
    return "".join(out)


def _anchor(s: str) -> str:
    return "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in str(s))


def _kv_table(d: Dict[str, Any]) -> str:
    def cell(v: Any) -> str:
        return _e(json.dumps(_clean(v), ensure_ascii=False) if isinstance(v, (dict, list)) else v)

    rows = "".join(f"<tr><th>{_e(k)}</th><td>{cell(v)}</td></tr>" for k, v in d.items())
    return f"<table>{rows}</table>"
