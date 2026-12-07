"""Verification engine.

Every claim goes through the same explicit pipeline. Each step appends a
*check* (rule id, outcome, message) to the result so that the final status can
always be traced back to the rules and records that produced it.

Status precedence (first match wins):

1. claim cannot be interpreted               -> NOT_VERIFIABLE
2. identity violation (claim names another patient / encounter) -> CONTRADICTED
3. temporal violation (claim refers to a time after ``as_of``)   -> CONTRADICTED
4. no usable evidence                        -> INSUFFICIENT_EVIDENCE
   (or CONTRADICTED by ``temporal.future_information`` when the claim only
   matches evidence unavailable at ``as_of`` and the policy is "contradict")
5. deciding evidence disagrees with itself   -> CONFLICTING_EVIDENCE
6. deciding evidence disagrees with claim    -> CONTRADICTED
7. otherwise                                 -> SUPPORTED

Absence of evidence never produces CONTRADICTED on its own.
"""

from __future__ import annotations

import bisect
import logging
import math
from collections import OrderedDict
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

from ._version import __version__
from .concepts import Concept, ConceptRegistry, is_missing_concept
from .evidence import EvidenceIndex, NormalizedRecord, normalize_id
from .parser import parse_claim_text
from .report import Report, VerificationResult
from .schema import CLAIM_FIELDS, Claim, NumberParseError, Status, is_na, parse_number, safe_str
from .timeutil import TimeParseError, parse_timestamp, resolve_timezone, to_iso
from .units import UnitDef, UnitError, conversion_slope, convert, parse_unit

logger = logging.getLogger("medtrace")

__all__ = ["Auditor", "coerce_claim"]

_COMPARATORS = {
    "=": "=", "==": "=", "eq": "=",
    ">": ">", "gt": ">", "above": ">", "greater than": ">",
    ">=": ">=", "≥": ">=", "ge": ">=",
    "<": "<", "lt": "<", "below": "<", "less than": "<",
    "<=": "<=", "≤": "<=", "le": "<=",
}
_DIRECTIONS = {
    "increasing": "increasing", "increase": "increasing", "increased": "increasing", "up": "increasing",
    "rising": "increasing", "rose": "increasing", "upward": "increasing",
    "decreasing": "decreasing", "decrease": "decreasing", "decreased": "decreasing", "down": "decreasing",
    "falling": "decreasing", "fell": "decreasing", "declining": "decreasing", "declined": "decreasing",
    "downward": "decreasing",
    "stable": "stable", "unchanged": "stable", "flat": "stable", "no change": "stable",
}
_SELECTORS = ("latest", "any", "all", "at")


class _Abort(Exception):
    """Internal: stop the pipeline with a final status."""

    def __init__(self, status: Status, rule: str, reason: str) -> None:
        super().__init__(reason)
        self.status = status
        self.rule = rule
        self.reason = reason


@dataclass
class _Ctx:
    claim: Claim
    checks: List[Dict[str, Any]] = field(default_factory=list)
    flags: List[str] = field(default_factory=list)
    excluded: "OrderedDict[str, List[str]]" = field(default_factory=OrderedDict)
    used: List[NormalizedRecord] = field(default_factory=list)
    used_values: Dict[str, Tuple[float, str]] = field(default_factory=dict)
    details: Dict[str, Any] = field(default_factory=dict)
    shadows: List[Tuple[NormalizedRecord, Optional[datetime]]] = field(default_factory=list)
    code: Optional[str] = None
    win_end_raw: Optional[datetime] = None
    as_of: Optional[datetime] = None
    selector: Optional[str] = None
    decided_time: Optional[datetime] = None
    trend_span: Optional[Tuple[datetime, datetime]] = None

    def check(self, rule: str, outcome: str, message: str) -> None:
        self.checks.append({"rule": rule, "outcome": outcome, "message": message})

    def flag(self, name: str) -> None:
        if name not in self.flags:
            self.flags.append(name)

    def exclude(self, reason: str, rec: NormalizedRecord) -> None:
        self.excluded.setdefault(reason, []).append(rec.record_id)


@dataclass
class _Cand:
    rec: NormalizedRecord
    value: float      # converted to target unit
    half: float       # reported precision (half ulp) in target unit
    same_unit: bool


def coerce_claim(item: Any, index: int) -> Claim:
    """Turn a mapping / string / Claim into a :class:`Claim` (no validation)."""
    if isinstance(item, Claim):
        c = item
    elif isinstance(item, str):
        c = Claim(kind="text", text=item)
    elif isinstance(item, Mapping):
        known = {k: (None if is_na(item[k]) else item[k]) for k in item if k in CLAIM_FIELDS and k != "metadata"}
        meta: Dict[str, Any] = {}
        if isinstance(item.get("metadata"), Mapping):
            meta.update(item["metadata"])
        for k in item:
            if k not in CLAIM_FIELDS:
                meta[str(k)] = item[k]
        if "type" in meta and "kind" not in known:
            t = meta.pop("type")
            known["kind"] = None if is_na(t) else t
        c = Claim(**known, metadata=meta)
    else:
        raise TypeError(f"unsupported claim type {type(item).__name__}")
    # Empty strings (typical for blank CSV cells) and NaN/NA mean "not provided".
    for name in CLAIM_FIELDS:
        v = getattr(c, name)
        if name != "metadata" and is_na(v):
            setattr(c, name, None)
        elif isinstance(v, str) and v.strip() == "" and name not in ("text",):
            setattr(c, name, None)
    if c.kind is None:
        c.kind = "value"
    if c.comparator is None:
        c.comparator = "="
    if c.trend_method is None:
        c.trend_method = "endpoints"
    if c.claim_id is None or not isinstance(c.claim_id, (str, int)) or isinstance(c.claim_id, bool) \
            or str(c.claim_id).strip() == "":
        if c.claim_id is not None:
            c.metadata = dict(c.metadata or {})
            c.metadata["_invalid_claim_id"] = safe_str(c.claim_id, 100)
        c.claim_id = f"claim-{index + 1}"
    else:
        c.claim_id = str(c.claim_id)
    if not isinstance(c.metadata, dict):
        c.metadata = {"value": c.metadata}
    return c


_STRING_FIELDS = ("kind", "concept", "unit", "comparator", "selector", "direction", "trend_method", "text")
_ID_FIELDS = ("code", "patient_id", "encounter_id")


def claim_schema_errors(c: Claim) -> List[str]:
    """Type errors that make a claim uninterpretable (never coerced silently)."""
    errs = []
    if "_invalid_claim_id" in (c.metadata or {}):
        errs.append("claim_id must be a string or integer")
    for name in _STRING_FIELDS:
        v = getattr(c, name)
        if v is not None and not isinstance(v, str):
            errs.append(f"{name} must be a string, got {type(v).__name__}")
    for name in _ID_FIELDS:
        v = getattr(c, name)
        if v is None:
            continue
        try:
            normalize_id(v)
        except TypeError:
            errs.append(f"{name} must be a string or integer, got {type(v).__name__}")
    return errs


class Auditor:
    """Verify structured claims against structured clinical evidence.

    Args:
        registry: concept registry (defaults to the built-in registry).
        assume_timezone: timezone applied to *naive* timestamps
            (``"UTC"``, ``"+09:00"``, ``"Asia/Seoul"``). Default ``None``
            rejects naive timestamps.
        precision: ``"reported"`` (default) - a claim matches if it equals the
            record after rounding to the claim's reported decimals (plus the
            record's own rounding when a unit conversion was needed);
            ``"exact"`` - only floating point noise is tolerated.
        observed_at_tolerance_minutes: how far a record's ``measured_at`` may
            be from a claim's ``observed_at``. Default 0 (exact time).
        future_match_policy: ``"contradict"`` (default) or ``"insufficient"``
            - status when a claim matches only evidence that was not available
            at ``as_of``.
        allow_undated: allow records without ``measured_at`` for selectors
            ``any``/``all`` without a window. Default ``False``.
        availability_policy: what to do with records that have no
            ``available_at`` when ``as_of`` is set. ``"assume"`` (default) treats
            them as available at ``measured_at`` but flags every result that
            relies on such an assumption (``AVAILABILITY_ASSUMED``);
            ``"strict"`` never assumes: such records are not used, and if they
            fall inside the deciding scope the result is
            ``INSUFFICIENT_EVIDENCE``.
        max_listed_ids: max record ids listed per exclusion reason.
        include_metadata: copy extra input columns (record metadata) into report
            provenance. Default ``False`` so that unrelated identifiers (names,
            dates of birth ...) present in the input are not copied into reports.
    """

    def __init__(
        self,
        registry: Optional[ConceptRegistry] = None,
        assume_timezone: Optional[str] = None,
        precision: str = "reported",
        observed_at_tolerance_minutes: float = 0.0,
        future_match_policy: str = "contradict",
        allow_undated: bool = False,
        availability_policy: str = "assume",
        max_listed_ids: int = 20,
        include_metadata: bool = False,
    ) -> None:
        if precision not in ("reported", "exact"):
            raise ValueError("precision must be 'reported' or 'exact'")
        if future_match_policy not in ("contradict", "insufficient"):
            raise ValueError("future_match_policy must be 'contradict' or 'insufficient'")
        if availability_policy not in ("assume", "strict"):
            raise ValueError("availability_policy must be 'assume' or 'strict'")
        self.availability_policy = availability_policy
        tol = float(observed_at_tolerance_minutes)
        if not math.isfinite(tol) or tol < 0:
            raise ValueError("observed_at_tolerance_minutes must be a finite non-negative number")
        try:
            tol_td = timedelta(minutes=tol)
        except OverflowError:
            raise ValueError("observed_at_tolerance_minutes is too large") from None
        if registry is not None and not isinstance(registry, ConceptRegistry):
            raise TypeError(f"registry must be a ConceptRegistry, got {type(registry).__name__}")
        if isinstance(max_listed_ids, bool) or not isinstance(max_listed_ids, int):
            raise TypeError("max_listed_ids must be an integer")
        if max_listed_ids < 0:
            raise ValueError("max_listed_ids must be >= 0")
        self.registry = registry or ConceptRegistry()
        self.assume_timezone = assume_timezone
        self._tz = resolve_timezone(assume_timezone)
        self.precision = precision
        self.observed_at_tolerance = tol_td
        self.future_match_policy = future_match_policy
        self.allow_undated = bool(allow_undated)
        self.max_listed_ids = int(max_listed_ids)
        self.include_metadata = bool(include_metadata)

    # ------------------------------------------------------------------ API
    def index(self, evidence: Any) -> EvidenceIndex:
        """Validate and index evidence once (reuse it for many ``verify`` calls)."""
        if isinstance(evidence, EvidenceIndex):
            return evidence
        if isinstance(evidence, (bytes, bytearray)) or (
                evidence is not None and not isinstance(evidence, Mapping) and not hasattr(evidence, "__iter__")):
            raise TypeError(f"evidence must be a list of records, a DataFrame or an EvidenceIndex, "
                            f"got {type(evidence).__name__}")
        return EvidenceIndex(evidence, self.registry, self._tz)

    def settings(self) -> Dict[str, Any]:
        return {
            "assume_timezone": self.assume_timezone,
            "precision": self.precision,
            "observed_at_tolerance_minutes": self.observed_at_tolerance.total_seconds() / 60.0,
            "future_match_policy": self.future_match_policy,
            "allow_undated": self.allow_undated,
            "availability_policy": self.availability_policy,
        }

    def verify(
        self,
        claims: Any,
        evidence: Any,
        patient_id: Any = None,
        encounter_id: Any = None,
        as_of: Any = None,
    ) -> Report:
        """Verify ``claims`` against ``evidence``.

        Args:
            claims: list of :class:`Claim`, dicts or strings (free text).
            evidence: list of :class:`EvidenceRecord` / dicts, a pandas
                DataFrame, or an :class:`EvidenceIndex`.
            patient_id: the patient the claims are about. If ``None``, every
                claim must carry its own ``patient_id`` (batch mode).
            encounter_id: optional admission/stay restriction.
            as_of: reference time; evidence not available at this time is
                excluded and claims about later times are flagged.
        """
        pid = normalize_id(patient_id)
        eid = normalize_id(encounter_id)
        claim_list = _as_list(claims)
        idx = self.index(evidence)
        try:
            as_of_dt = parse_timestamp(as_of, self._tz)
        except TimeParseError as exc:
            raise ValueError(f"invalid as_of: {exc}") from None
        warnings: List[str] = []
        if as_of_dt is None:
            warnings.append("as_of not provided: temporal availability (look-ahead) checks are disabled")
        if not claim_list:
            warnings.append("no claims supplied")
        if len(idx) == 0:
            warnings.append("no evidence records supplied")
        if as_of_dt is not None and len(idx):
            scoped = [r for r in idx.records if r.measured is not None and (pid is None or r.patient == pid)]
            missing = sum(1 for r in scoped if not r.available_provided)
            if 0 < missing < len(scoped):
                warnings.append(f"{missing} of {len(scoped)} dated record(s) have no available_at; "
                                + ("they are assumed available at measured_at (results relying on them are "
                                   "flagged AVAILABILITY_ASSUMED)" if self.availability_policy == "assume"
                                   else "they are not used (availability_policy='strict')"))
        if as_of_dt is not None and len(idx) and not any(
                _present(r.raw.available_at) and (pid is None or r.patient == pid) for r in idx.records):
            warnings.append("no record has available_at: results are assumed available at measured_at, so "
                            "look-ahead through late-reported results cannot be detected")
        results: List[VerificationResult] = []
        seen_ids: Dict[str, int] = {}
        for i, item in enumerate(claim_list):
            results.append(self._verify_one(item, i, idx, pid, eid, as_of_dt))
            cid = results[-1].claim_id
            seen_ids[cid] = seen_ids.get(cid, 0) + 1
        dups = sorted(k for k, v in seen_ids.items() if v > 1)
        if dups:
            warnings.append("duplicate claim ids: " + ", ".join(dups[:20]))
        metadata = {
            "medtrace_version": __version__,
            "generated_at": to_iso(datetime.now(timezone.utc).replace(microsecond=0)),
            "patient_id": pid,
            "encounter_id": eid,
            "as_of": to_iso(as_of_dt),
            "settings": self.settings(),
            "n_claims": len(results),
            "n_evidence_records": len(idx),
            "warnings": warnings,
        }
        logger.info("verified %d claims against %d records", len(results), len(idx))
        return Report(results, metadata, idx.issues(patient=pid))

    def verify_batch(self, jobs: Iterable[Mapping[str, Any]], evidence: Any = None) -> List[Report]:
        """Run several verifications. Each job is a dict with ``claims`` and
        optionally ``evidence``, ``patient_id``, ``encounter_id``, ``as_of``.
        A shared ``evidence`` is indexed once."""
        if isinstance(jobs, (str, bytes, Mapping)):
            raise TypeError("jobs must be an iterable of dicts")
        shared = self.index(evidence) if evidence is not None else None
        out = []
        for job in jobs:
            if not isinstance(job, Mapping):
                raise TypeError(f"each job must be a dict, got {type(job).__name__}")
            ev = job.get("evidence", shared)
            if ev is None:
                raise ValueError("each job needs 'evidence' unless a shared evidence is given")
            out.append(self.verify(job.get("claims", []), ev, job.get("patient_id"),
                                   job.get("encounter_id"), job.get("as_of")))
        return out

    # ------------------------------------------------------------ pipeline
    def _verify_one(self, item: Any, i: int, idx: EvidenceIndex, pid: Optional[str],
                    eid: Optional[str], as_of: Optional[datetime]) -> VerificationResult:
        try:
            claim = coerce_claim(item, i)
        except TypeError as exc:
            claim = Claim(claim_id=f"claim-{i + 1}", kind="invalid")
            ctx = _Ctx(claim)
            ctx.check("claim.schema", "fail", str(exc))
            return self._result(ctx, Status.NOT_VERIFIABLE, "claim.schema", str(exc))
        ctx = _Ctx(claim)
        ctx.as_of = as_of
        try:
            errs = claim_schema_errors(claim)
            if errs:
                raise _Abort(Status.NOT_VERIFIABLE, "claim.schema", "; ".join(errs))
            kind = str(claim.kind or "value").strip().lower()
            if kind == "text":
                claim, kind = self._parse_text(ctx, claim)
            if kind not in ("value", "trend"):
                raise _Abort(Status.NOT_VERIFIABLE, "claim.schema",
                             f"unsupported claim kind {claim.kind!r} (supported: value, trend, text)")
            ctx.check("claim.schema", "pass", f"claim kind '{kind}'")
            patient, encounter = self._check_identity(ctx, claim, pid, eid)
            concept = self._resolve_concept(ctx, claim)
            if kind == "value":
                status, rule, reason = self._verify_value(ctx, claim, concept, idx, patient, encounter, as_of)
            else:
                status, rule, reason = self._verify_trend(ctx, claim, concept, idx, patient, encounter, as_of)
            status, rule, reason = self._apply_shadows(ctx, kind, status, rule, reason)
        except _Abort as ab:
            status, rule, reason = ab.status, ab.rule, ab.reason
            if not any(c["rule"] == ab.rule and c["outcome"] == "fail" for c in ctx.checks):
                ctx.check(ab.rule, "fail", ab.reason)
        return self._result(ctx, status, rule, reason)

    _DECIDING_RULES = frozenset({"numeric.compare", "conflict.same_time", "trend.direction", "trend.monotonic",
                                 "trend.range", "trend.ambiguous"})

    def _apply_shadows(self, ctx: _Ctx, kind: str, status: Status, rule: str, reason: str
                       ) -> Tuple[Status, str, str]:
        """Downgrade a verdict when a relevant record exists but could not be used
        (unparseable value, unknown/missing/incompatible unit, invalid timestamp)
        and that record could have changed the verdict."""
        if not ctx.shadows or rule not in self._DECIDING_RULES:
            return status, rule, reason
        sel = ctx.selector
        hits: List[NormalizedRecord] = []
        flag = "UNUSABLE_RECORD_IN_SCOPE"
        if kind == "value":
            if sel == "latest" and ctx.decided_time is not None:
                hits = [r for r, t in ctx.shadows if t is None or t >= ctx.decided_time]
                flag = "UNUSABLE_NEWER_RECORD"
            elif sel == "at":
                hits = [r for r, _ in ctx.shadows]
            elif sel == "all" and status == Status.SUPPORTED:
                hits = [r for r, _ in ctx.shadows]
            elif sel == "any" and status == Status.CONTRADICTED:
                hits = [r for r, _ in ctx.shadows]
        elif ctx.trend_span is not None:
            t0, t1 = ctx.trend_span
            hits = [r for r, t in ctx.shadows if t is None or t < t0 or t > t1]
            claimed = ctx.details.get("direction_claimed")
            if not hits and status == Status.SUPPORTED and (
                    claimed == "stable" or ctx.details.get("method") == "monotonic"):
                hits = [r for r, _ in ctx.shadows]
        if not hits:
            return status, rule, reason
        ids = [r.record_id for r in hits]
        ctx.flag(flag)
        ctx.details["unusable_record_ids"] = ids[: self.max_listed_ids]
        ctx.check("evidence.unusable_record", "fail",
                  f"{len(ids)} relevant record(s) could not be used and could change the verdict "
                  f"(would have been {status.value}): {', '.join(ids[:5])}")
        return (Status.INSUFFICIENT_EVIDENCE, "evidence.unusable_record",
                f"{len(ids)} relevant record(s) ({', '.join(ids[:5])}) have an unusable value, unit or timestamp "
                f"and could change the verdict; without them the result would be {status.value}")

    def _result(self, ctx: _Ctx, status: Status, rule: str, reason: str) -> VerificationResult:
        excluded = OrderedDict()
        for k, ids in ctx.excluded.items():
            excluded[k] = {"count": len(ids), "record_ids": ids[: self.max_listed_ids]}
        used = []
        for r in ctx.used:
            p = r.provenance(self.include_metadata)
            if r.record_id in ctx.used_values:
                v, u = ctx.used_values[r.record_id]
                p["compared_value"] = v
                p["compared_unit"] = u
            used.append(p)
        return VerificationResult(
            claim_id=str(ctx.claim.claim_id),
            status=status,
            rule=rule,
            reason=reason,
            claim=ctx.claim.to_dict(),
            checks=ctx.checks,
            evidence_used=used,
            excluded=dict(excluded),
            flags=list(ctx.flags),
            details=ctx.details,
        )

    # ------------------------------------------------------------- steps
    def _parse_text(self, ctx: _Ctx, claim: Claim) -> Tuple[Claim, str]:
        text = claim.text if claim.text is not None else ""
        parsed, why = parse_claim_text(str(text), self.registry)
        if parsed is None:
            raise _Abort(Status.NOT_VERIFIABLE, "parse.text",
                         f"text could not be parsed into a supported claim ({why}); it was NOT verified")
        for name in ("claim_id", "patient_id", "encounter_id", "observed_at", "window_start", "window_end",
                     "selector", "tolerance_abs", "tolerance_rel", "threshold", "trend_method"):
            v = getattr(claim, name)
            if v is not None and (name != "trend_method" or v != "endpoints"):
                setattr(parsed, name, v)
        parsed.text = claim.text
        parsed.metadata = dict(claim.metadata)
        ctx.claim = parsed
        ctx.flag("PARSED_FROM_TEXT")
        ctx.check("parse.text", "pass", f"parsed free text as a '{parsed.kind}' claim")
        return parsed, parsed.kind

    def _check_identity(self, ctx: _Ctx, claim: Claim, pid: Optional[str],
                        eid: Optional[str]) -> Tuple[str, Optional[str]]:
        cp = normalize_id(claim.patient_id)
        if pid is not None and cp is not None and cp != pid:
            ctx.flag("PATIENT_ID_MISMATCH")
            raise _Abort(Status.CONTRADICTED, "identity.patient",
                         f"claim refers to patient '{cp}' but the verification target is patient '{pid}'")
        patient = cp or pid
        if patient is None:
            raise _Abort(Status.NOT_VERIFIABLE, "identity.patient",
                         "no patient_id: pass patient_id to verify() or set it on the claim")
        ctx.check("identity.patient", "pass", f"target patient '{patient}'")
        ce = normalize_id(claim.encounter_id)
        if eid is not None and ce is not None and ce != eid:
            ctx.flag("ENCOUNTER_ID_MISMATCH")
            raise _Abort(Status.CONTRADICTED, "identity.encounter",
                         f"claim refers to encounter '{ce}' but the verification target is encounter '{eid}'")
        encounter = ce or eid
        if encounter is not None:
            ctx.check("identity.encounter", "pass", f"restricted to encounter '{encounter}'")
        return patient, encounter

    def _resolve_concept(self, ctx: _Ctx, claim: Claim) -> Concept:
        conflict = self.registry.conflict(claim.concept, claim.code)
        if conflict is not None:
            raise _Abort(Status.NOT_VERIFIABLE, "concept.match",
                         f"claim concept name resolves to '{conflict[0]}' but its code resolves to '{conflict[1]}'")
        if not is_missing_concept(claim.code):
            ctx.code = str(claim.code).strip().lower()
        concept = self.registry.resolve(claim.concept, claim.code)
        if concept is None:
            raise _Abort(Status.NOT_VERIFIABLE, "concept.match", "claim has no concept")
        if concept.id.startswith("custom:"):
            ctx.flag("UNREGISTERED_CONCEPT")
            ctx.check("concept.match", "warn",
                      f"concept '{concept.display}' is not registered; only exact name matches and "
                      "same-dimension unit conversion are used")
        else:
            ctx.check("concept.match", "pass", f"concept resolved to '{concept.id}' (exact id/alias/code match)")
        return concept

    def _claim_unit(self, ctx: _Ctx, claim: Claim, concept: Concept, required: bool) -> Optional[UnitDef]:
        if claim.unit is None or (isinstance(claim.unit, str) and claim.unit.strip() == ""):
            if concept.unitless:
                return parse_unit("1")
            if not required:
                return None
            ctx.flag("UNIT_MISSING")
            raise _Abort(Status.NOT_VERIFIABLE, "unit.missing",
                         "claim has no unit; the value is ambiguous for this concept")
        try:
            ud = parse_unit(str(claim.unit))
        except UnitError as exc:
            ctx.flag("UNIT_UNKNOWN")
            raise _Abort(Status.NOT_VERIFIABLE, "unit.unknown", str(exc))
        if concept.dimensions and ud.dimension not in concept.dimensions:
            ctx.flag("UNIT_INCOMPATIBLE")
            raise _Abort(Status.NOT_VERIFIABLE, "unit.incompatible",
                         f"unit '{ud.symbol}' ({ud.dimension}) is not supported for concept '{concept.id}' in the "
                         f"current concept definition (supported dimensions: {', '.join(concept.dimensions)})")
        ctx.check("unit.claim", "pass", f"claim unit '{ud.symbol}' ({ud.dimension})")
        return ud

    def _time(self, ctx: _Ctx, value: Any, name: str) -> Optional[datetime]:
        try:
            return parse_timestamp(value, self._tz)
        except TimeParseError as exc:
            raise _Abort(Status.NOT_VERIFIABLE, "temporal.claim_time", f"invalid claim {name}: {exc}")

    def _window(self, ctx: _Ctx, claim: Claim, as_of: Optional[datetime]
                ) -> Tuple[Optional[datetime], Optional[datetime]]:
        ws = self._time(ctx, claim.window_start, "window_start")
        we = self._time(ctx, claim.window_end, "window_end")
        if ws is not None and we is not None and ws > we:
            raise _Abort(Status.NOT_VERIFIABLE, "temporal.claim_time", "window_start is after window_end")
        ctx.win_end_raw = we
        if as_of is not None:
            if ws is not None and ws > as_of:
                ctx.flag("FUTURE_REFERENCE")
                raise _Abort(Status.CONTRADICTED, "temporal.claim_after_as_of",
                             f"claim window starts at {to_iso(ws)}, after as_of {to_iso(as_of)}")
            if we is not None and we > as_of:
                ctx.flag("WINDOW_CLIPPED_TO_AS_OF")
                ctx.check("temporal.window", "warn",
                          f"window_end {to_iso(we)} is after as_of; clipped to {to_iso(as_of)}")
                we = as_of
            if we is None:
                we = as_of
        return ws, we

    # ----------------------------------------------------------- gathering
    _SHADOW_ISSUES = frozenset({"non_numeric_value", "non_finite_value", "unit_unknown", "unit_missing",
                                "unit_incompatible", "invalid_timestamp", "ambiguous_field_name"})

    def _gather(self, ctx: _Ctx, idx: EvidenceIndex, concept: Concept, patient: str,
                encounter: Optional[str], as_of: Optional[datetime], target: Optional[UnitDef],
                ws: Optional[datetime], we: Optional[datetime], needs_time: bool,
                explicit_window: bool = False, win_end: Optional[datetime] = None,
                claim_code: Optional[str] = None,
                ) -> Tuple[List[_Cand], Dict[str, List[_Cand]], Optional[UnitDef]]:
        """Apply identity/code/encounter/value/unit/time filters.

        Order matters: the claim's own time window is applied *before* the
        ``as_of`` cutoff, so that records outside the claimed time are never
        used as look-ahead evidence against the claim.

        Returns usable candidates and *diagnostic* candidates (records that
        were excluded for a reason that is useful to explain a mismatch).
        Records that would have been relevant but are unusable (bad value, unit
        or timestamp) are collected in ``ctx.shadows``.
        """
        usable: List[_Cand] = []
        diag: Dict[str, List[_Cand]] = {"future": [], "other_encounter": [], "outside_window": []}
        records = idx.by_patient_concept.get((patient, concept.id), [])
        end = win_end if win_end is not None else (we if explicit_window else None)

        def in_window(t: datetime) -> bool:
            return not (ws is not None and t < ws) and not (end is not None and t > end)

        for r in records:
            if r.duplicate_of is not None:
                ctx.exclude("duplicate_record", r)
                continue
            if claim_code is not None and not is_missing_concept(r.raw.code) and \
                    str(r.raw.code).strip().lower() != claim_code:
                a = self.registry.lookup(code=claim_code)
                b = self.registry.lookup(code=r.raw.code)
                if a is None or b is None or a.id != b.id:
                    ctx.exclude("code_mismatch", r)
                    continue
            if encounter is not None and r.encounter != encounter:
                if r.encounter is None:
                    ctx.exclude("encounter_unknown", r)
                    continue
                other_enc = True
            else:
                other_enc = False
            reason = None
            if r.value is None:
                reason = r.value_issue or "missing_value"
            elif r.unit is None:
                reason = r.unit_issue or "unit_missing"
            elif r.time_issue is not None and (r.measured is None or as_of is not None):
                reason = "invalid_timestamp"
            cand = None
            if reason is None:
                if target is None:
                    target = r.unit
                try:
                    v = convert(r.value, r.unit, target, concept)
                    slope = conversion_slope(r.unit, target, concept)
                    cand = _Cand(r, v, r.half_ulp * slope, r.unit == target)
                except UnitError:
                    reason = "unit_incompatible"
            if reason is not None:
                ctx.exclude("other_encounter" if other_enc else reason, r)
                if not other_enc and reason in self._SHADOW_ISSUES:
                    if r.measured is None:
                        if reason == "invalid_timestamp":
                            ctx.shadows.append((r, None))  # time unknown: could be the newest record
                    elif in_window(r.measured) and (as_of is None or (
                            r.measured <= as_of and (r.available is None or r.available <= as_of))):
                        ctx.shadows.append((r, r.measured))
                continue
            assert cand is not None
            if other_enc:
                ctx.exclude("other_encounter", r)
                diag["other_encounter"].append(cand)
                continue
            if r.measured is None:
                if needs_time or explicit_window or (as_of is not None and not self.allow_undated):
                    ctx.exclude("undated", r)
                    continue
                if as_of is not None and r.raw.available_at not in (None, "") and \
                        (r.available is None or r.available > as_of):
                    ctx.exclude("not_yet_available_at_as_of", r)
                    continue
                usable.append(cand)
                continue
            if (ws is not None and r.measured < ws) or (end is not None and r.measured > end):
                ctx.exclude("outside_window", r)
                diag["outside_window"].append(cand)
                continue
            if as_of is not None:
                if r.measured > as_of:
                    ctx.exclude("measured_after_as_of", r)
                    diag["future"].append(cand)
                    continue
                if r.available is None or (self.availability_policy == "strict" and not r.available_provided):
                    ctx.exclude("availability_unknown", r)
                    if in_window(r.measured):
                        ctx.shadows.append((r, r.measured))  # might have been available: cannot be ignored
                    continue
                if r.available > as_of:
                    ctx.exclude("not_yet_available_at_as_of", r)
                    diag["future"].append(cand)
                    continue
            if we is not None and r.measured > we:
                ctx.exclude("outside_window", r)
                continue
            usable.append(cand)
        n_total = len(records)
        n_excl = sum(len(v) for v in ctx.excluded.values())
        if usable:
            ctx.check("evidence.availability", "pass",
                      f"{len(usable)} usable record(s) for patient '{patient}', concept '{concept.id}' "
                      f"({n_excl} excluded)")
        else:
            ctx.check("evidence.availability", "fail",
                      f"no usable record for patient '{patient}', concept '{concept.id}' "
                      f"({n_total} candidate record(s), all excluded)")
        if as_of is not None:
            n_future = len(ctx.excluded.get("measured_after_as_of", [])) + \
                len(ctx.excluded.get("not_yet_available_at_as_of", []))
            ctx.check("temporal.as_of_cutoff", "pass" if n_future == 0 else "info",
                      f"{n_future} record(s) excluded as not available at as_of {to_iso(as_of)}")
        return usable, diag, target

    def _other_patient_matches(self, idx: EvidenceIndex, concept: Concept, patient: str,
                               target: UnitDef, pred, window: Optional[Tuple[float, float]] = None
                               ) -> List[NormalizedRecord]:
        """Records of *other* patients whose value satisfies ``pred``.

        ``window`` is an optional (low, high) range in the target unit; when the
        concept has a canonical unit it is used with a sorted index so that the
        look-up does not scan every record of the concept.
        """
        records: Iterable[NormalizedRecord] = idx.by_concept.get(concept.id, [])
        vi = idx.value_index(concept) if window is not None else None
        if vi is not None:
            canon, values, recs, max_half = vi
            try:
                lo = convert(window[0], target, canon, concept)
                hi = convert(window[1], target, canon, concept)
            except UnitError:
                lo = hi = None  # type: ignore[assignment]
            if lo is not None and hi is not None:
                lo, hi = min(lo, hi), max(lo, hi)
                pad = max_half + 1e-9 * max(1.0, abs(lo), abs(hi))
                a = bisect.bisect_left(values, lo - pad)
                b = bisect.bisect_right(values, hi + pad)
                records = recs[a:b]
        out = []
        for r in records:
            if r.patient == patient or r.value is None or r.unit is None:
                continue
            try:
                v = convert(r.value, r.unit, target, concept)
                h = r.half_ulp * conversion_slope(r.unit, target, concept)
            except UnitError:
                continue
            if pred(_Cand(r, v, h, r.unit == target)):
                out.append(r)
                if len(out) >= self.max_listed_ids:
                    break
        return out

    # ---------------------------------------------------------- comparison
    def _match(self, claim_v: float, claim_h: float, cmp: str, c: _Cand,
               tol_abs: Optional[float], tol_rel: Optional[float]) -> bool:
        r = c.value
        eps = 1e-9 * max(1.0, abs(claim_v), abs(r))
        if cmp == ">":
            return r - claim_v > eps
        if cmp == ">=":
            return r - claim_v >= -eps
        if cmp == "<":
            return claim_v - r > eps
        if cmp == "<=":
            return claim_v - r >= -eps
        if tol_abs is not None or tol_rel is not None:
            tol = max(tol_abs or 0.0, (tol_rel or 0.0) * abs(r))
        elif self.precision == "exact":
            tol = 0.0
        else:
            tol = claim_h + (0.0 if c.same_unit else c.half)
        return abs(claim_v - r) <= tol + eps

    @staticmethod
    def _consistent(cands: Sequence[_Cand]) -> bool:
        for i in range(len(cands)):
            for j in range(i + 1, len(cands)):
                a, b = cands[i], cands[j]
                eps = 1e-9 * max(1.0, abs(a.value), abs(b.value))
                same = a.rec.unit == b.rec.unit
                tol = eps if same else a.half + b.half + eps
                if abs(a.value - b.value) > tol:
                    return False
        return True

    @staticmethod
    def _groups(cands: Sequence[_Cand]) -> List[Tuple[Optional[datetime], List[_Cand]]]:
        out: "OrderedDict[Optional[datetime], List[_Cand]]" = OrderedDict()
        for c in sorted(cands, key=lambda c: (c.rec.measured is None,
                                               c.rec.measured or datetime.min.replace(tzinfo=timezone.utc),
                                               c.rec.record_id)):
            out.setdefault(c.rec.measured, []).append(c)
        return list(out.items())

    def _use(self, ctx: _Ctx, cands: Iterable[_Cand], unit: UnitDef) -> None:
        for c in cands:
            if all(c.rec is not u for u in ctx.used):
                ctx.used.append(c.rec)
                ctx.used_values[c.rec.record_id] = (c.value, unit.symbol)
                if ctx.as_of is not None and c.rec.measured is not None and not c.rec.available_provided \
                        and "AVAILABILITY_ASSUMED" not in ctx.flags:
                    ctx.flag("AVAILABILITY_ASSUMED")
                    ctx.check("temporal.availability_assumed", "warn",
                              f"record '{c.rec.record_id}' has no available_at; it was assumed available at its "
                              "measured_at. Use availability_policy='strict' to refuse this assumption")

    # --------------------------------------------------------------- value
    def _verify_value(self, ctx: _Ctx, claim: Claim, concept: Concept, idx: EvidenceIndex, patient: str,
                      encounter: Optional[str], as_of: Optional[datetime]) -> Tuple[Status, str, str]:
        try:
            parsed = parse_number(claim.value)
        except NumberParseError as exc:
            raise _Abort(Status.NOT_VERIFIABLE, "numeric.claim_value", f"claim value is invalid: {exc}")
        if parsed is None:
            raise _Abort(Status.NOT_VERIFIABLE, "numeric.claim_value", "claim has no numeric value")
        cv, ch = parsed
        cmp = _COMPARATORS.get(str(claim.comparator or "=").strip().lower())
        if cmp is None:
            raise _Abort(Status.NOT_VERIFIABLE, "numeric.comparator",
                         f"unsupported comparator {claim.comparator!r}")
        tol_abs = _opt_nonneg(claim.tolerance_abs, "tolerance_abs")
        tol_rel = _opt_nonneg(claim.tolerance_rel, "tolerance_rel")
        target = self._claim_unit(ctx, claim, concept, required=True)
        assert target is not None
        obs = self._time(ctx, claim.observed_at, "observed_at")
        selector = (str(claim.selector).strip().lower() if claim.selector else None)
        if selector is not None and selector not in _SELECTORS:
            raise _Abort(Status.NOT_VERIFIABLE, "claim.selector",
                         f"unsupported selector {claim.selector!r} (use latest, any, all)")
        if obs is not None:
            if selector not in (None, "at"):
                raise _Abort(Status.NOT_VERIFIABLE, "claim.selector",
                             "observed_at cannot be combined with selector "
                             f"'{selector}'; use window_start/window_end instead")
            if claim.window_start is not None or claim.window_end is not None:
                raise _Abort(Status.NOT_VERIFIABLE, "claim.selector",
                             "observed_at cannot be combined with window_start/window_end")
            selector = "at"
            if as_of is not None and obs > as_of:
                ctx.flag("FUTURE_REFERENCE")
                raise _Abort(Status.CONTRADICTED, "temporal.claim_after_as_of",
                             f"claim refers to {to_iso(obs)}, after as_of {to_iso(as_of)}")
            tol = self.observed_at_tolerance
            try:
                ws = obs - tol
            except OverflowError:
                ws = datetime.min.replace(tzinfo=timezone.utc)
            try:
                we = obs + tol
            except OverflowError:
                we = datetime.max.replace(tzinfo=timezone.utc)
            ctx.win_end_raw = we
            if as_of is not None and we > as_of:
                we = as_of
            ctx.check("temporal.window", "pass",
                      f"records measured at {to_iso(obs)} (tolerance {tol.total_seconds() / 60:g} min)")
        else:
            if selector == "at":
                raise _Abort(Status.NOT_VERIFIABLE, "claim.selector", "selector 'at' requires observed_at")
            selector = selector or "latest"
            ws, we = self._window(ctx, claim, as_of)
            ctx.check("temporal.window", "pass",
                      f"selector '{selector}' over window [{to_iso(ws) or '-inf'}, {to_iso(we) or '+inf'}]")
        ctx.selector = selector
        ctx.details.update({"selector": selector, "window_start": to_iso(ws), "window_end": to_iso(we),
                            "claim_value": cv, "claim_unit": target.symbol, "comparator": cmp})

        explicit = (selector == "at" or self._time(ctx, claim.window_start, "window_start") is not None
                    or self._time(ctx, claim.window_end, "window_end") is not None)
        usable, diag, _ = self._gather(ctx, idx, concept, patient, encounter, as_of, target, ws, we,
                                       needs_time=selector in ("latest", "at"), explicit_window=explicit,
                                       win_end=ctx.win_end_raw, claim_code=ctx.code)

        def pred(c: _Cand) -> bool:
            return self._match(cv, ch, cmp, c, tol_abs, tol_rel)

        tol_desc = ("explicit tolerance" if (tol_abs is not None or tol_rel is not None)
                    else f"{self.precision} precision")
        mix_window: Optional[Tuple[float, float]] = None
        if cmp == "=":
            if tol_abs is not None or tol_rel is not None:
                rel = tol_rel or 0.0
                span = math.inf if rel >= 1 else max(tol_abs or 0.0, rel * abs(cv) / (1 - rel))
            else:
                span = ch if self.precision == "reported" else 0.0
            mix_window = (cv - span, cv + span)

        if not usable:
            return self._no_evidence(ctx, idx, concept, patient, target, diag, pred, as_of, mix_window)

        groups = self._groups(usable)

        def verdict(g: Sequence[_Cand]) -> str:
            m = [pred(c) for c in g]
            if all(m):
                return "match"
            if not any(m):
                return "mismatch"
            return "conflict"

        def note_conflicts(gs) -> None:
            bad = [t for t, g in gs if not self._consistent(g)]
            if bad:
                ctx.flag("CONFLICTING_RECORDS")
                ctx.check("conflict.same_time", "warn",
                          f"records disagree at {len(bad)} time point(s): " + ", ".join(to_iso(t) or "undated"
                                                                                for t in bad[:5]))
            else:
                ctx.check("conflict.same_time", "pass", "no same-time disagreement among deciding records")

        if selector in ("latest", "at"):
            if selector == "latest":
                t, g = groups[-1]
                ctx.decided_time = t
                where = f"latest record(s) at {to_iso(t)}"
                note_conflicts([groups[-1]])
            else:
                g = [c for _, gg in groups for c in gg]
                where = "record(s) at the claimed time"
                note_conflicts([(None, g)] if len({c.rec.measured for c in g}) > 1 else groups)
            self._use(ctx, g, target)
            vd = verdict(g)
            if vd == "conflict":
                ctx.check("numeric.compare", "fail", f"{where} disagree: some match the claim, some do not")
                return (Status.CONFLICTING_EVIDENCE, "conflict.same_time",
                        f"{where} disagree with each other: some support and some contradict the claim")
            if vd == "match":
                ctx.check("numeric.compare", "pass", f"{where} match the claim ({tol_desc})")
                return (Status.SUPPORTED, "numeric.compare",
                        f"{where}: {_vals(g, target)} matches claim {cmp} {_fmt(cv)} {target.symbol}")
            ctx.check("numeric.compare", "fail", f"{where} do not match the claim ({tol_desc})")
            extra = ""
            if selector == "latest":
                older = [c for _, gg in groups[:-1] for c in gg if pred(c)]
                if older:
                    ctx.flag("OUTDATED_VALUE_MATCH")
                    ctx.details["matching_older_record_ids"] = [c.rec.record_id for c in older][: self.max_listed_ids]
                    extra = " (the claim matches an older record instead)"
            self._diagnose(ctx, idx, concept, patient, target, diag, pred, mix_window)
            self._precision_note(ctx, cv, ch, cmp, g)
            return (Status.CONTRADICTED, "numeric.compare",
                    f"{where}: {_vals(g, target)} does not match claim {cmp} {_fmt(cv)} {target.symbol}{extra}")

        # any / all
        note_conflicts(groups)
        verdicts = [(verdict(g), g) for _, g in groups]
        good = [c for v, g in verdicts if v == "match" for c in g]
        bad = [c for v, g in verdicts if v == "mismatch" for c in g]
        mixed = [c for v, g in verdicts if v == "conflict" for c in g]
        if selector == "any":
            if good:
                self._use(ctx, good, target)
                ctx.check("numeric.compare", "pass", f"{len(good)} record(s) in window match ({tol_desc})")
                return (Status.SUPPORTED, "numeric.compare",
                        f"{len(good)} of {len(usable)} record(s) in the window match the claim")
            if mixed:
                self._use(ctx, mixed, target)
                ctx.check("numeric.compare", "fail", "the only matching records are contradicted at the same time")
                return (Status.CONFLICTING_EVIDENCE, "conflict.same_time",
                        "the only matching records conflict with other records at the same time")
            self._use(ctx, bad, target)
            ctx.check("numeric.compare", "fail", f"no record in window matches ({tol_desc})")
            self._diagnose(ctx, idx, concept, patient, target, diag, pred, mix_window)
            return (Status.CONTRADICTED, "numeric.compare",
                    f"none of {len(usable)} record(s) in the window match the claim")
        if bad:
            self._use(ctx, bad, target)
            ctx.check("numeric.compare", "fail", f"{len(bad)} record(s) in window do not match ({tol_desc})")
            self._diagnose(ctx, idx, concept, patient, target, diag, pred, mix_window)
            return (Status.CONTRADICTED, "numeric.compare",
                    f"{len(bad)} of {len(usable)} record(s) in the window do not match the claim")
        if mixed:
            self._use(ctx, mixed, target)
            ctx.check("numeric.compare", "fail", "some same-time records support and others contradict the claim")
            return (Status.CONFLICTING_EVIDENCE, "conflict.same_time",
                    "records at the same time disagree about the claim")
        self._use(ctx, good, target)
        ctx.check("numeric.compare", "pass", f"all {len(good)} record(s) in window match ({tol_desc})")
        return (Status.SUPPORTED, "numeric.compare", f"all {len(good)} record(s) in the window match the claim")

    def _precision_note(self, ctx: _Ctx, cv: float, ch: float, cmp: str, g: Sequence[_Cand]) -> None:
        if cmp != "=" or self.precision != "reported":
            return
        for c in g:
            if c.same_unit and abs(cv - c.value) <= c.rec.half_ulp + 1e-9 * max(1.0, abs(cv)) and ch < c.rec.half_ulp:
                ctx.flag("CLAIM_MORE_PRECISE_THAN_RECORD")
                ctx.check("numeric.precision", "info",
                          "claim states more decimal places than the record; the difference is within the "
                          "record's rounding but not the claim's")
                return

    def _diagnose(self, ctx: _Ctx, idx: EvidenceIndex, concept: Concept, patient: str, target: UnitDef,
                  diag: Dict[str, List[_Cand]], pred, window: Optional[Tuple[float, float]] = None) -> None:
        fut = [c for c in diag["future"] if pred(c)]
        if fut:
            ctx.flag("FUTURE_LEAKAGE_SUSPECTED")
            ctx.details["matching_future_record_ids"] = [c.rec.record_id for c in fut][: self.max_listed_ids]
            ctx.check("temporal.future_information", "warn",
                      f"claim matches {len(fut)} record(s) not available at as_of")
        enc = [c for c in diag["other_encounter"] if pred(c)]
        if enc:
            ctx.flag("POSSIBLE_ENCOUNTER_MIXUP")
            ctx.details["matching_other_encounter_record_ids"] = [c.rec.record_id for c in enc][: self.max_listed_ids]
            ctx.check("identity.encounter", "warn",
                      f"claim matches {len(enc)} record(s) from another encounter of the same patient")
        win = [c for c in diag["outside_window"] if pred(c)]
        if win:
            ctx.flag("VALUE_MATCHES_OTHER_TIME")
            ctx.details["matching_other_time_record_ids"] = [c.rec.record_id for c in win][: self.max_listed_ids]
            ctx.check("temporal.window", "warn",
                      f"claim matches {len(win)} record(s) of this patient at a different time")
        other = [] if window is None else self._other_patient_matches(idx, concept, patient, target, pred, window)
        if other:
            ctx.flag("POSSIBLE_PATIENT_MIXUP")
            ctx.details["matching_other_patient_record_ids"] = [r.record_id for r in other]
            ctx.check("identity.patient", "warn",
                      f"claim matches {len(other)} record(s) belonging to other patients")

    def _no_evidence(self, ctx: _Ctx, idx: EvidenceIndex, concept: Concept, patient: str, target: UnitDef,
                     diag: Dict[str, List[_Cand]], pred, as_of: Optional[datetime],
                     mix_window: Optional[Tuple[float, float]] = None) -> Tuple[Status, str, str]:
        self._diagnose(ctx, idx, concept, patient, target, diag, pred, mix_window)
        fut = [c for c in diag["future"] if pred(c)]
        if fut and self.future_match_policy == "contradict":
            self._use(ctx, fut, target)
            return (Status.CONTRADICTED, "temporal.future_information",
                    f"the claim matches only record(s) that were not available at as_of {to_iso(as_of)} "
                    "(look-ahead / future information)")
        reasons = ", ".join(f"{k}={len(v)}" for k, v in ctx.excluded.items()) or "no records for this concept"
        return (Status.INSUFFICIENT_EVIDENCE, "evidence.availability",
                f"no usable evidence for this patient and concept ({reasons}); the claim is not judged false")

    # --------------------------------------------------------------- trend
    def _verify_trend(self, ctx: _Ctx, claim: Claim, concept: Concept, idx: EvidenceIndex, patient: str,
                      encounter: Optional[str], as_of: Optional[datetime]) -> Tuple[Status, str, str]:
        direction = _DIRECTIONS.get(str(claim.direction or "").strip().lower())
        if direction is None:
            raise _Abort(Status.NOT_VERIFIABLE, "trend.direction",
                         f"unsupported or missing trend direction {claim.direction!r} "
                         "(use increasing, decreasing or stable)")
        if claim.observed_at is not None:
            raise _Abort(Status.NOT_VERIFIABLE, "claim.selector",
                         "trend claims use window_start/window_end, not observed_at")
        method = str(claim.trend_method or "endpoints").strip().lower()
        if method not in ("endpoints", "monotonic"):
            raise _Abort(Status.NOT_VERIFIABLE, "trend.method",
                         f"unsupported trend_method {claim.trend_method!r} (endpoints, monotonic)")
        try:
            th = parse_number(claim.threshold)
        except NumberParseError as exc:
            raise _Abort(Status.NOT_VERIFIABLE, "trend.threshold", f"invalid threshold: {exc}")
        threshold = th[0] if th else None
        if threshold is not None and threshold < 0:
            raise _Abort(Status.NOT_VERIFIABLE, "trend.threshold", "threshold must be non-negative")
        target = self._claim_unit(ctx, claim, concept, required=threshold is not None)
        if target is None and concept.canonical_unit:
            target = parse_unit(concept.canonical_unit)
        if direction == "stable" and threshold is None:
            raise _Abort(Status.NOT_VERIFIABLE, "trend.threshold",
                         "'stable' is ambiguous without an explicit threshold (maximum allowed change)")
        ws, we = self._window(ctx, claim, as_of)
        ctx.check("temporal.window", "pass",
                  f"trend window [{to_iso(ws) or '-inf'}, {to_iso(we) or '+inf'}], method '{method}'")
        explicit = ctx.win_end_raw is not None or ws is not None
        usable, diag, target = self._gather(ctx, idx, concept, patient, encounter, as_of, target, ws, we,
                                            needs_time=True, explicit_window=explicit,
                                            win_end=ctx.win_end_raw, claim_code=ctx.code)
        ctx.details.update({"direction_claimed": direction, "window_start": to_iso(ws), "window_end": to_iso(we),
                            "method": method, "threshold": threshold,
                            "unit": target.symbol if target else None})
        groups = self._groups(usable)
        ctx.details["n_timepoints"] = len(groups)
        if len(groups) < 2:
            fut_groups = self._groups(usable + diag["future"])
            if len(fut_groups) >= 2 and self._unambiguous_dir(fut_groups, threshold) == direction:
                ctx.flag("FUTURE_LEAKAGE_SUSPECTED")
                ctx.check("temporal.future_information", "warn",
                          "the claimed direction appears only if records unavailable at as_of are used")
                if self.future_match_policy == "contradict":
                    self._use(ctx, [c for _, g in fut_groups for c in g], target)
                    return (Status.CONTRADICTED, "temporal.future_information",
                            "the claimed trend is only observable using records not available at as_of")
            self._use(ctx, usable, target or parse_unit("1"))
            ctx.check("trend.points", "fail", f"{len(groups)} distinct time point(s); at least 2 are required")
            return (Status.INSUFFICIENT_EVIDENCE, "trend.points",
                    f"only {len(groups)} distinct time point(s) in the window; a direction cannot be determined")
        (t0, g0), (t1, g1) = groups[0], groups[-1]
        ctx.trend_span = (t0, t1)
        assert target is not None
        self._use(ctx, g0 + g1, target)
        if any(not self._consistent(g) for _, g in groups):
            ctx.flag("CONFLICTING_RECORDS")
            ctx.check("conflict.same_time", "warn", "some time points have disagreeing records")
        else:
            ctx.check("conflict.same_time", "pass", "no same-time disagreement")
        if not (self._consistent(g0) and self._consistent(g1)):
            outcomes = {self._trend_dir([(t0, [a]), (t1, [b])], threshold)[0::3]
                        for a in g0 for b in g1}
            if len(outcomes) > 1:
                ctx.check("trend.direction", "fail", "endpoint records disagree and imply different directions")
                return (Status.CONFLICTING_EVIDENCE, "conflict.same_time",
                        "records at a trend endpoint disagree and the direction depends on which one is used")
        observed, delta, band, ambiguous = self._trend_dir(groups, threshold)
        ctx.details.update({
            "first": {"time": to_iso(t0), "value": _mean(g0), "record_ids": [c.rec.record_id for c in g0]},
            "last": {"time": to_iso(t1), "value": _mean(g1), "record_ids": [c.rec.record_id for c in g1]},
            "delta": delta, "noise_band": band, "direction_observed": observed,
            "series": [{"time": to_iso(t), "value": _mean(g)} for t, g in groups[:200]],
        })
        nonmono = self._non_monotonic(groups, band if threshold is None else threshold)
        if nonmono:
            ctx.flag("NON_MONOTONIC")
        if ambiguous:
            ctx.check("trend.direction", "fail",
                      f"change {_fmt(delta)} is within the reporting precision ({_fmt(band)}); direction is ambiguous")
            return (Status.INSUFFICIENT_EVIDENCE, "trend.ambiguous",
                    f"the change between first and last value ({_fmt(delta)} {target.symbol}) is within the "
                    "reported precision; increase/decrease is not determined")
        basis = (f"threshold {_fmt(threshold)} {target.symbol}" if threshold is not None
                 else "reported precision")
        if direction == "stable" and threshold is not None:
            vals = [_mean(g) for _, g in groups]
            spread = max(vals) - min(vals)
            ctx.details["range"] = spread
            if spread > threshold + 1e-9 * max(1.0, max(abs(v) for v in vals)):
                ctx.check("trend.range", "fail",
                          f"values span {_fmt(spread)} {target.symbol} within the window, more than the "
                          f"threshold {_fmt(threshold)}")
                return (Status.CONTRADICTED, "trend.range",
                        f"values range from {_fmt(min(vals))} to {_fmt(max(vals))} {target.symbol} in the window "
                        f"(span {_fmt(spread)} > threshold {_fmt(threshold)}); not stable")
            ctx.check("trend.range", "pass", f"all values within {_fmt(threshold)} {target.symbol}")
        if method == "monotonic" and nonmono and direction != "stable":
            ctx.check("trend.direction", "fail", "series is not monotonic")
            return (Status.CONTRADICTED, "trend.monotonic",
                    "the series changes direction within the window (monotonic trend required)")
        if observed == direction:
            ctx.check("trend.direction", "pass", f"observed '{observed}' ({basis})")
            return (Status.SUPPORTED, "trend.direction",
                    f"{_fmt(_mean(g0))} -> {_fmt(_mean(g1))} {target.symbol} from {to_iso(t0)} to {to_iso(t1)} "
                    f"is '{observed}' ({basis})")
        ctx.check("trend.direction", "fail", f"observed '{observed}', claimed '{direction}' ({basis})")
        if diag["future"]:
            fg = self._groups(usable + diag["future"])
            if self._unambiguous_dir(fg, threshold) == direction:
                ctx.flag("FUTURE_LEAKAGE_SUSPECTED")
                ctx.check("temporal.future_information", "warn",
                          "the claimed direction appears if records unavailable at as_of are included")
        return (Status.CONTRADICTED, "trend.direction",
                f"{_fmt(_mean(g0))} -> {_fmt(_mean(g1))} {target.symbol} from {to_iso(t0)} to {to_iso(t1)} "
                f"is '{observed}', not '{direction}' ({basis})")

    @staticmethod
    def _trend_dir(groups, threshold: Optional[float]) -> Tuple[str, float, float, bool]:
        g0, g1 = groups[0][1], groups[-1][1]
        v0, v1 = _mean(g0), _mean(g1)
        delta = v1 - v0
        eps = 1e-9 * max(1.0, abs(v0), abs(v1))
        band = max(c.half for c in g0) + max(c.half for c in g1)
        if threshold is not None:
            if delta > threshold + eps:
                return "increasing", delta, band, False
            if delta < -threshold - eps:
                return "decreasing", delta, band, False
            return "stable", delta, band, False
        if abs(delta) <= eps:
            return "stable", delta, band, False
        if abs(delta) <= band + eps:
            return ("increasing" if delta > 0 else "decreasing"), delta, band, True
        return ("increasing" if delta > 0 else "decreasing"), delta, band, False

    def _unambiguous_dir(self, groups, threshold: Optional[float]) -> Optional[str]:
        observed, _, _, ambiguous = self._trend_dir(groups, threshold)
        return None if ambiguous else observed

    @staticmethod
    def _non_monotonic(groups, tol: float) -> bool:
        vals = [_mean(g) for _, g in groups]
        signs = set()
        for a, b in zip(vals, vals[1:]):
            d = b - a
            if abs(d) > tol + 1e-9 * max(1.0, abs(a), abs(b)):
                signs.add(d > 0)
        return len(signs) > 1


# ---------------------------------------------------------------- helpers
def _mean(g: Sequence[_Cand]) -> float:
    return sum(c.value for c in g) / len(g)


def _vals(g: Sequence[_Cand], unit: UnitDef) -> str:
    vs = sorted({_fmt(c.value) for c in g})
    return " / ".join(vs) + f" {unit.symbol}"


def _fmt(v: Optional[float]) -> str:
    if v is None:
        return "None"
    return f"{v:.6g}"


def _opt_nonneg(v: Any, name: str) -> Optional[float]:
    try:
        p = parse_number(v)
    except NumberParseError as exc:
        raise _Abort(Status.NOT_VERIFIABLE, "numeric.tolerance", f"invalid {name}: {exc}")
    if p is None:
        return None
    if p[0] < 0:
        raise _Abort(Status.NOT_VERIFIABLE, "numeric.tolerance", f"{name} must be non-negative")
    return p[0]


def _present(v: Any) -> bool:
    if v is None:
        return False
    if isinstance(v, float) and v != v:
        return False
    return not (isinstance(v, str) and v.strip() == "")


def _as_list(claims: Any) -> List[Any]:
    if claims is None:
        return []
    if isinstance(claims, (bytes, bytearray)):
        raise TypeError("claims must be a list of claims (dicts / Claim / str), not bytes")
    if isinstance(claims, (str, Mapping, Claim)):
        if isinstance(claims, Mapping) and "claims" in claims and isinstance(claims["claims"], list):
            return list(claims["claims"])
        return [claims]
    to_dict = getattr(claims, "to_dict", None)
    if callable(to_dict) and hasattr(claims, "columns"):
        return list(to_dict(orient="records"))
    try:
        return list(claims)
    except TypeError:
        raise TypeError(f"claims must be a list of claims, got {type(claims).__name__}") from None
