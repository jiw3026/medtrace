"""Loading claims and evidence from JSON, JSON Lines and CSV/TSV files."""

from __future__ import annotations

import csv
import json
import os
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Union

from .schema import CLAIM_FIELDS, EVIDENCE_FIELDS

__all__ = ["InputError", "load_claims", "load_evidence", "load_records", "MIMIC_IV_LABEVENTS_FIELD_MAP"]

PathLike = Union[str, "os.PathLike[str]"]

#: Column mapping for a MIMIC-IV ``labevents`` extract joined with ``d_labitems``.
#: Concepts still need to resolve (via ``label`` or registered itemid codes).
MIMIC_IV_LABEVENTS_FIELD_MAP: Dict[str, str] = {
    "labevent_id": "record_id",
    "subject_id": "patient_id",
    "hadm_id": "encounter_id",
    "label": "concept",
    "itemid": "code",
    "valuenum": "value",
    "valueuom": "unit",
    "charttime": "measured_at",
    "storetime": "available_at",
}


class InputError(ValueError):
    """Raised for unreadable or structurally invalid input files."""


def _detect(path: Path, fmt: Optional[str]) -> str:
    if fmt:
        f = fmt.lower().lstrip(".")
        if f not in ("json", "jsonl", "ndjson", "csv", "tsv"):
            raise InputError(f"unsupported format {fmt!r}")
        return "jsonl" if f == "ndjson" else f
    suf = path.suffix.lower()
    if suf in (".json",):
        return "json"
    if suf in (".jsonl", ".ndjson"):
        return "jsonl"
    if suf == ".csv":
        return "csv"
    if suf in (".tsv", ".tab"):
        return "tsv"
    raise InputError(f"cannot infer format of {path.name!r}; use .json, .jsonl, .csv or .tsv (or pass fmt=)")


def load_records(path: PathLike, fmt: Optional[str] = None, list_keys=("records",)) -> List[Dict[str, Any]]:
    """Load a list of flat records from a file."""
    p = Path(path)
    if not p.exists():
        raise InputError(f"file not found: {p}")
    if p.is_dir():
        raise InputError(f"expected a file, got a directory: {p}")
    kind = _detect(p, fmt)
    try:
        raw = p.read_bytes()
    except OSError as exc:
        raise InputError(f"cannot read {p}: {exc}") from None
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise InputError(f"{p.name}: file is not valid UTF-8 ({exc.reason} at byte {exc.start})") from None
    if kind == "json":
        try:
            data = json.loads(text, parse_constant=_reject_constant)
        except json.JSONDecodeError as exc:
            raise InputError(f"{p.name}: invalid JSON at line {exc.lineno}, column {exc.colno}: {exc.msg}") from None
        except ValueError as exc:
            raise InputError(f"{p.name}: {exc}") from None
        if isinstance(data, Mapping):
            for k in list_keys:
                if k in data:
                    data = data[k]
                    break
            else:
                raise InputError(f"{p.name}: JSON object must contain one of {list(list_keys)} "
                                 "or the file must be a JSON array")
        if not isinstance(data, list):
            raise InputError(f"{p.name}: expected a JSON array of objects")
        for i, item in enumerate(data):
            if not isinstance(item, Mapping):
                raise InputError(f"{p.name}: item {i} is {type(item).__name__}, expected an object")
        return [dict(x) for x in data]
    if kind == "jsonl":
        out = []
        for ln, line in enumerate(text.splitlines(), 1):
            if not line.strip():
                continue
            try:
                obj = json.loads(line, parse_constant=_reject_constant)
            except json.JSONDecodeError as exc:
                raise InputError(f"{p.name}: invalid JSON on line {ln}: {exc.msg}") from None
            except ValueError as exc:
                raise InputError(f"{p.name}: line {ln}: {exc}") from None
            if not isinstance(obj, Mapping):
                raise InputError(f"{p.name}: line {ln} is not a JSON object")
            out.append(dict(obj))
        return out
    delim = "," if kind == "csv" else "\t"
    try:
        reader = csv.DictReader(text.splitlines(), delimiter=delim, strict=True)
        rows = []
        header = reader.fieldnames
        if not header:
            return []
        if len(set(header)) != len(header):
            raise InputError(f"{p.name}: duplicate column names in header")
        for row in reader:
            if None in row:
                raise InputError(f"{p.name}: line {reader.line_num} has more fields than the header")
            if any(v is None for v in row.values()):
                raise InputError(f"{p.name}: line {reader.line_num} has fewer fields than the header")
            rows.append({k.strip(): (v if v is None else v.strip()) for k, v in row.items()})
        return rows
    except csv.Error as exc:
        raise InputError(f"{p.name}: malformed CSV: {exc}") from None


def _reject_constant(name: str) -> Any:
    raise ValueError(f"non-standard JSON constant {name!r} is not allowed")


def _apply_map(rows: List[Dict[str, Any]], field_map: Optional[Mapping[str, str]],
               allowed: tuple) -> List[Dict[str, Any]]:
    if not field_map:
        return rows
    for dst in field_map.values():
        if dst not in allowed:
            raise InputError(f"field_map target {dst!r} is not a schema field ({', '.join(allowed)})")
    out = []
    for row in rows:
        new: Dict[str, Any] = {}
        for k, v in row.items():
            target = field_map.get(k, k)
            if target in new and k not in field_map:
                # mapped column wins over an identically named unmapped column
                new.setdefault("metadata_" + k, v)
                continue
            new[target] = v
        out.append(new)
    return out


def load_evidence(path: PathLike, field_map: Optional[Mapping[str, str]] = None,
                  fmt: Optional[str] = None) -> List[Dict[str, Any]]:
    """Load evidence records. ``field_map`` renames source columns to schema
    fields, e.g. ``{"subject_id": "patient_id", "charttime": "measured_at"}``.
    Unknown columns are kept as record metadata."""
    rows = _apply_map(load_records(path, fmt, ("evidence", "records")), field_map, EVIDENCE_FIELDS)
    if rows and not any("concept" in r or "code" in r for r in rows):
        raise InputError(f"{Path(path).name}: evidence has neither a 'concept' nor a 'code' column "
                         "(use field_map to rename your columns)")
    if rows and not any("value" in r for r in rows):
        raise InputError(f"{Path(path).name}: evidence has no 'value' column (use field_map)")
    return rows


def load_claims(path: PathLike, field_map: Optional[Mapping[str, str]] = None,
                fmt: Optional[str] = None) -> List[Dict[str, Any]]:
    """Load claims (JSON array, ``{"claims": [...]}``, JSONL or CSV)."""
    return _apply_map(load_records(path, fmt, ("claims", "records")), field_map, CLAIM_FIELDS + ("type",))
