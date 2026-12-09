"""Loading claims and evidence from JSON, JSON Lines and CSV/TSV files."""

from __future__ import annotations

import csv
import io
import json
import os
import re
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
    if fmt is not None and not isinstance(fmt, str):
        raise InputError(f"fmt must be a string such as 'csv' or 'json', got {type(fmt).__name__}")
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
        if _too_deep(text):
            raise InputError(f"{p.name}: JSON is nested too deeply (limit {MAX_JSON_DEPTH} levels)")
        try:
            data = json.loads(text, parse_constant=_reject_constant, object_pairs_hook=_no_duplicate_keys)
        except json.JSONDecodeError as exc:
            raise InputError(f"{p.name}: invalid JSON at line {exc.lineno}, column {exc.colno}: {exc.msg}") from None
        except RecursionError:
            raise InputError(f"{p.name}: JSON is nested too deeply") from None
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
        # split on "\n" only: str.splitlines() would also split on U+2028 etc. inside JSON strings
        for ln, line in enumerate(text.split("\n"), 1):
            line = line.rstrip("\r")
            if not line.strip():
                continue
            if _too_deep(line):
                raise InputError(f"{p.name}: line {ln}: JSON is nested too deeply (limit {MAX_JSON_DEPTH} levels)")
            try:
                obj = json.loads(line, parse_constant=_reject_constant, object_pairs_hook=_no_duplicate_keys)
            except json.JSONDecodeError as exc:
                raise InputError(f"{p.name}: invalid JSON on line {ln}: {exc.msg}") from None
            except RecursionError:
                raise InputError(f"{p.name}: line {ln}: JSON is nested too deeply") from None
            except ValueError as exc:
                raise InputError(f"{p.name}: line {ln}: {exc}") from None
            if not isinstance(obj, Mapping):
                raise InputError(f"{p.name}: line {ln} is not a JSON object")
            out.append(dict(obj))
        return out
    delim = "," if kind == "csv" else "\t"
    try:
        _raise_field_limit()
        # newline="" keeps quoted multi-line cells and Unicode line separators intact
        reader = csv.DictReader(io.StringIO(text, newline=""), delimiter=delim, strict=True)
        rows = []
        header = reader.fieldnames
        if not header:
            return []
        stripped = [h.strip() for h in header]
        if any(h == "" for h in stripped):
            raise InputError(f"{p.name}: empty column name in header")
        if len(set(stripped)) != len(stripped):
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


_FIELD_LIMIT_SET = False


def _raise_field_limit() -> None:
    global _FIELD_LIMIT_SET
    if not _FIELD_LIMIT_SET:
        csv.field_size_limit(64 * 1024 * 1024)  # 64 MB per cell (default 128 KB rejects long notes)
        _FIELD_LIMIT_SET = True


def _no_duplicate_keys(pairs):
    keys = [k for k, _ in pairs]
    dup = sorted({k for k in keys if keys.count(k) > 1})
    if dup:
        raise ValueError(f"duplicate key(s) in JSON object: {', '.join(map(str, dup))}")
    return dict(pairs)


def near_miss_fields(keys, allowed) -> Dict[str, str]:
    """Columns that look like a schema field but are spelled differently
    (``Available_At``, ``measured at``, ``Patient-ID``) -> ``{column: field}``."""
    out = {}
    allowed_set = set(allowed)
    for k in keys:
        ks = str(k)
        if ks in allowed_set:
            continue
        norm = "_".join(ks.strip().lower().replace("-", " ").replace("_", " ").split())
        if norm in allowed_set:
            out[ks] = norm
    return out


def _check_near_miss(path: PathLike, rows: List[Dict[str, Any]], allowed: tuple) -> None:
    keys: set = set()
    for r in rows:
        keys.update(r.keys())
    bad = near_miss_fields(keys, allowed)
    if bad:
        pairs = ", ".join(f"{k!r} -> {v!r}" for k, v in sorted(bad.items()))
        raise InputError(f"{Path(path).name}: column name(s) look like schema fields but do not match exactly: "
                         f"{pairs}. Rename them or pass field_map (e.g. --map {next(iter(sorted(bad)))}="
                         f"{bad[next(iter(sorted(bad)))]})")


MAX_JSON_DEPTH = 512
_JSON_STRING = re.compile(r'"(?:\\.|[^"\\])*"')
_BRACKET = re.compile(r"[\[\]{}]")


def _too_deep(text: str, limit: int = MAX_JSON_DEPTH) -> bool:
    """True if arrays/objects nest deeper than `limit` (checked before parsing, so the result does not depend on
    the Python version's recursion limit or stack size)."""
    if text.count("[") + text.count("{") <= limit:
        return False
    depth = 0
    for m in _BRACKET.finditer(_JSON_STRING.sub("", text)):
        if m.group() in "[{":
            depth += 1
            if depth > limit:
                return True
        else:
            depth -= 1
    return False


def _reject_constant(name: str) -> Any:
    raise ValueError(f"non-standard JSON constant {name!r} is not allowed")


def _validate_map(field_map: Any, allowed: tuple) -> Dict[str, str]:
    if not isinstance(field_map, Mapping):
        raise InputError(f"field_map must be a mapping of source column -> schema field, "
                         f"got {type(field_map).__name__}")
    out: Dict[str, str] = {}
    seen: Dict[str, str] = {}
    for src, dst in field_map.items():
        if not isinstance(src, str) or not isinstance(dst, str) or not src.strip():
            raise InputError(f"invalid field_map entry {src!r}: {dst!r}")
        if dst not in allowed:
            raise InputError(f"field_map target {dst!r} is not a schema field ({', '.join(allowed)})")
        if dst in seen:
            raise InputError(f"field_map maps both {seen[dst]!r} and {src!r} to the same field {dst!r}")
        seen[dst] = src
        out[src.strip()] = dst
    return out


def _apply_map(rows: List[Dict[str, Any]], field_map: Optional[Mapping[str, str]],
               allowed: tuple) -> List[Dict[str, Any]]:
    """Rename columns. Independent of column order: a mapped column always wins, and an
    unmapped column whose name equals a mapping target is kept as ``source_<name>``."""
    if field_map is None:
        return rows
    fmap = _validate_map(field_map, allowed)
    if not fmap:
        return rows
    targets = set(fmap.values())
    out = []
    for row in rows:
        new: Dict[str, Any] = {}
        for k, v in row.items():
            if k in fmap:
                new[fmap[k]] = v
        for k, v in row.items():
            if k in fmap:
                continue
            if k in targets:
                new["source_" + k] = v
            elif k not in new:
                new[k] = v
        out.append(new)
    return out


def load_evidence(path: PathLike, field_map: Optional[Mapping[str, str]] = None,
                  fmt: Optional[str] = None) -> List[Dict[str, Any]]:
    """Load evidence records. ``field_map`` renames source columns to schema
    fields, e.g. ``{"subject_id": "patient_id", "charttime": "measured_at"}``.
    Unknown columns are kept as record metadata."""
    rows = _apply_map(load_records(path, fmt, ("evidence", "records")), field_map, EVIDENCE_FIELDS)
    _check_near_miss(path, rows, EVIDENCE_FIELDS)
    if rows and not any("concept" in r or "code" in r for r in rows):
        raise InputError(f"{Path(path).name}: evidence has neither a 'concept' nor a 'code' column "
                         "(use field_map to rename your columns)")
    if rows and not any("value" in r for r in rows):
        raise InputError(f"{Path(path).name}: evidence has no 'value' column (use field_map)")
    return rows


def load_claims(path: PathLike, field_map: Optional[Mapping[str, str]] = None,
                fmt: Optional[str] = None) -> List[Dict[str, Any]]:
    """Load claims (JSON array, ``{"claims": [...]}``, JSONL or CSV)."""
    rows = _apply_map(load_records(path, fmt, ("claims", "records")), field_map, CLAIM_FIELDS + ("type",))
    _check_near_miss(path, rows, CLAIM_FIELDS + ("type",))
    return rows
