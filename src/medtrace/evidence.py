"""Normalisation and indexing of evidence records."""

from __future__ import annotations

import logging
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import datetime, tzinfo
from typing import Any, Dict, Iterable, List, Mapping, Optional, Tuple

from .concepts import Concept, ConceptRegistry
from .schema import EVIDENCE_FIELDS, EvidenceRecord, NumberParseError, parse_number
from .timeutil import TimeParseError, parse_timestamp, to_iso
from .units import UnitDef, UnitError, parse_unit

logger = logging.getLogger("medtrace")

__all__ = ["NormalizedRecord", "EvidenceIndex", "coerce_evidence", "normalize_id"]


def normalize_id(value: Any) -> Optional[str]:
    """Normalise patient / encounter identifiers to strings.

    ``12345``, ``12345.0`` (pandas float columns) and ``" 12345 "`` all become
    ``"12345"``. Missing values become ``None``.
    """
    if value is None:
        return None
    if isinstance(value, bool):
        return str(value)
    if isinstance(value, float):
        if value != value:  # NaN
            return None
        if value.is_integer():
            return str(int(value))
        return repr(value)
    s = str(value).strip()
    if s == "" or s.lower() in ("nan", "none", "null"):
        return None
    return s


def coerce_evidence(item: Any) -> EvidenceRecord:
    """Turn a mapping / EvidenceRecord into an :class:`EvidenceRecord`."""
    if isinstance(item, EvidenceRecord):
        return item
    if isinstance(item, Mapping):
        known = {k: item[k] for k in item if k in EVIDENCE_FIELDS and k != "metadata"}
        meta: Dict[str, Any] = {}
        if isinstance(item.get("metadata"), Mapping):
            meta.update(item["metadata"])
        for k in item:
            if k not in EVIDENCE_FIELDS:
                meta[str(k)] = item[k]
        return EvidenceRecord(**known, metadata=meta)
    raise TypeError(f"evidence item must be a mapping or EvidenceRecord, got {type(item).__name__}")


@dataclass
class NormalizedRecord:
    record_id: str
    raw: EvidenceRecord
    patient: Optional[str]
    encounter: Optional[str]
    concept: Optional[Concept]
    value: Optional[float] = None
    half_ulp: float = 0.0
    value_issue: Optional[str] = None
    unit: Optional[UnitDef] = None
    unit_issue: Optional[str] = None
    measured: Optional[datetime] = None
    available: Optional[datetime] = None
    time_issue: Optional[str] = None
    duplicate_of: Optional[str] = None
    issues: List[str] = field(default_factory=list)

    @property
    def concept_id(self) -> Optional[str]:
        return self.concept.id if self.concept else None

    def provenance(self, include_metadata: bool = True) -> Dict[str, Any]:
        r = self.raw
        d: Dict[str, Any] = {
            "record_id": self.record_id,
            "source": None if r.source is None else str(r.source),
            "patient_id": self.patient,
            "encounter_id": self.encounter,
            "concept": None if r.concept is None else str(r.concept),
            "code": None if r.code is None else str(r.code),
            "concept_id": self.concept_id,
            "value": self.value,
            "unit": None if r.unit is None else str(r.unit),
            "measured_at": to_iso(self.measured),
            "available_at": to_iso(self.available),
        }
        if include_metadata and r.metadata:
            d["metadata"] = {str(k): _safe(v) for k, v in r.metadata.items()}
        return d


def _safe(v: Any) -> Any:
    if v is None or isinstance(v, (str, int, bool)):
        return v
    if isinstance(v, float):
        return v if v == v and v not in (float("inf"), float("-inf")) else str(v)
    return str(v)


class EvidenceIndex:
    """Validated, indexed evidence. Build once, reuse for many verifications."""

    def __init__(self, evidence: Iterable[Any], registry: ConceptRegistry,
                 assume_tz: Optional[tzinfo] = None) -> None:
        self.registry = registry
        self.assume_tz = assume_tz
        self.records: List[NormalizedRecord] = []
        self.by_patient_concept: Dict[Tuple[Optional[str], str], List[NormalizedRecord]] = defaultdict(list)
        self.by_concept: Dict[str, List[NormalizedRecord]] = defaultdict(list)
        self.patients: set = set()
        seen: Dict[str, Tuple[Any, ...]] = {}
        for i, item in enumerate(_iterate(evidence)):
            rec = self._normalize(item, i)
            key = _content_key(rec.raw)
            if rec.record_id in seen:
                if seen[rec.record_id] == key:
                    rec.duplicate_of = rec.record_id
                    rec.issues.append("duplicate_record")
                else:
                    rec.issues.append("duplicate_record_id")
            else:
                seen[rec.record_id] = key
            self.records.append(rec)
            if rec.concept is not None:
                self.by_patient_concept[(rec.patient, rec.concept.id)].append(rec)
                self.by_concept[rec.concept.id].append(rec)
            if rec.patient is not None:
                self.patients.add(rec.patient)
        for lst in list(self.by_patient_concept.values()) + list(self.by_concept.values()):
            lst.sort(key=_sort_key)
        logger.debug("indexed %d evidence records", len(self.records))

    # ------------------------------------------------------------------
    def _normalize(self, item: Any, i: int) -> NormalizedRecord:
        try:
            raw = coerce_evidence(item)
        except TypeError:
            raw = EvidenceRecord(record_id=f"row-{i + 1}")
            rec = NormalizedRecord(f"row-{i + 1}", raw, None, None, None)
            rec.issues.append("invalid_record_type")
            rec.value_issue = "invalid_record_type"
            return rec
        rid = normalize_id(raw.record_id)
        issues: List[str] = []
        if rid is None:
            rid = f"row-{i + 1}"
            issues.append("missing_record_id")
        patient = normalize_id(raw.patient_id)
        if patient is None:
            issues.append("missing_patient_id")
        encounter = normalize_id(raw.encounter_id)
        concept = None
        try:
            concept = self.registry.resolve(raw.concept, raw.code)
        except Exception:  # pragma: no cover - defensive
            concept = None
        if concept is None:
            issues.append("missing_concept")
        rec = NormalizedRecord(rid, raw, patient, encounter, concept, issues=issues)
        # value
        try:
            parsed = parse_number(raw.value)
        except NumberParseError as exc:
            rec.value_issue = exc.code + "_value" if not exc.code.endswith("_value") else exc.code
            rec.issues.append(rec.value_issue)
        else:
            if parsed is None:
                rec.value_issue = "missing_value"
                rec.issues.append("missing_value")
            else:
                rec.value, rec.half_ulp = parsed
        # unit
        if raw.unit is None or (isinstance(raw.unit, str) and raw.unit.strip() == "") or raw.unit != raw.unit:
            if concept is not None and concept.unitless:
                rec.unit = parse_unit("1")
            else:
                rec.unit_issue = "unit_missing"
                rec.issues.append("unit_missing")
        else:
            try:
                rec.unit = parse_unit(raw.unit if isinstance(raw.unit, str) else str(raw.unit))
            except UnitError as exc:
                rec.unit_issue = exc.code
                rec.issues.append(exc.code)
        # time
        try:
            rec.measured = parse_timestamp(raw.measured_at, self.assume_tz)
        except TimeParseError as exc:
            rec.time_issue = "measured_at_" + exc.code
            rec.issues.append(rec.time_issue)
        try:
            avail = parse_timestamp(raw.available_at, self.assume_tz)
        except TimeParseError as exc:
            avail = None
            rec.time_issue = rec.time_issue or ("available_at_" + exc.code)
            rec.issues.append("available_at_" + exc.code)
        if rec.measured is not None and avail is not None and avail < rec.measured:
            rec.issues.append("available_before_measured")
            avail = rec.measured  # a result cannot be available before it was measured
        if avail is None and raw.available_at not in (None, "") and rec.time_issue:
            rec.available = None
        else:
            rec.available = avail if avail is not None else rec.measured
        return rec

    # ------------------------------------------------------------------
    def value_index(self, concept: Concept):
        """Lazily built, sorted index of values (in the concept's canonical unit)
        used for fast cross-patient look-ups. Returns ``None`` if the concept
        has no canonical unit."""
        cache = self.__dict__.setdefault("_value_index", {})
        if concept.id in cache:
            return cache[concept.id]
        if not concept.canonical_unit:
            cache[concept.id] = None
            return None
        from .units import conversion_slope, convert  # local import avoids cycles
        canon = parse_unit(concept.canonical_unit)
        rows = []
        max_half = 0.0
        for r in self.by_concept.get(concept.id, []):
            if r.value is None or r.unit is None or r.duplicate_of is not None:
                continue
            try:
                v = convert(r.value, r.unit, canon, concept)
                h = r.half_ulp * conversion_slope(r.unit, canon, concept)
            except UnitError:
                continue
            rows.append((v, r))
            max_half = max(max_half, h)
        rows.sort(key=lambda x: x[0])
        out = (canon, [v for v, _ in rows], [r for _, r in rows], max_half)
        cache[concept.id] = out
        return out

    def issues(self, patient: Optional[str] = None, limit: int = 1000) -> Dict[str, Any]:
        """Data-quality issues (record ids and issue codes only; no values)."""
        counts: Counter = Counter()
        items: List[Dict[str, str]] = []
        for r in self.records:
            if patient is not None and r.patient != patient:
                continue
            for code in r.issues:
                counts[code] += 1
                if len(items) < limit:
                    items.append({"record_id": r.record_id, "issue": code})
        return {"counts": dict(sorted(counts.items())), "items": items,
                "truncated": sum(counts.values()) > len(items)}

    def __len__(self) -> int:
        return len(self.records)


def _sort_key(r: NormalizedRecord) -> Tuple[int, Any, str]:
    if r.measured is None:
        return (1, datetime.min.isoformat(), r.record_id)
    return (0, r.measured.isoformat(), r.record_id)


def _content_key(raw: EvidenceRecord) -> Tuple[Any, ...]:
    return tuple(str(getattr(raw, f)) for f in ("patient_id", "encounter_id", "concept", "code", "value",
                                                 "unit", "measured_at", "available_at", "source"))


def _iterate(evidence: Any) -> Iterable[Any]:
    if evidence is None:
        return []
    to_dict = getattr(evidence, "to_dict", None)
    if callable(to_dict) and hasattr(evidence, "columns"):  # pandas DataFrame
        return to_dict(orient="records")
    if isinstance(evidence, Mapping):
        for key in ("evidence", "records"):
            if key in evidence and isinstance(evidence[key], list):
                return evidence[key]
        return [evidence]
    if isinstance(evidence, (str, bytes)):
        raise TypeError("evidence must be records, not a string; use medtrace.load_evidence(path) for files")
    return evidence
