"""Unit parsing and concept-aware unit conversion.

Design rules (deliberately conservative):

* Units are parsed only from an explicit alias table. Unknown unit strings are
  never guessed.
* Conversion inside one physical dimension (e.g. mg/dL -> g/L) is generic and
  safe for any concept.
* Conversion *across* dimensions (mass <-> molar <-> equivalent concentration)
  requires concept-specific constants (molar mass, valence) and is only
  performed when the concept explicitly allows both dimensions.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from typing import TYPE_CHECKING, Dict, Optional, Tuple

if TYPE_CHECKING:  # pragma: no cover
    from .concepts import Concept

__all__ = [
    "UnitDef",
    "UnitError",
    "parse_unit",
    "normalize_unit_text",
    "convert",
    "conversion_slope",
    "known_units",
]


class UnitError(ValueError):
    """Raised when a unit is unknown or a conversion is not valid."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class UnitDef:
    """A unit within a physical dimension.

    ``base = value * factor + offset`` converts a value to the dimension's base
    unit (offset is only non-zero for temperature scales).
    """

    symbol: str
    dimension: str
    factor: float
    offset: float = 0.0

    def to_base(self, value: float) -> float:
        return value * self.factor + self.offset

    def from_base(self, value: float) -> float:
        return (value - self.offset) / self.factor


# --------------------------------------------------------------------------
# Dimensions and their base units
#   mass_concentration      g/L
#   molar_concentration     mol/L
#   equivalent_concentration Eq/L
#   number_concentration    1/L
#   activity_concentration  U/L   (U and IU treated as equivalent)
#   fraction                1     (percent = 0.01)
#   dimensionless           1     (ratio / score / pH)
#   pressure                Pa
#   frequency               1/min
#   temperature             degC  (affine)
#   mass                    kg
#   length                  m
#   time                    s
#   volume                  L
#   volume_rate             mL/h
#   molar_ratio             mmol/mol (kept separate on purpose; e.g. HbA1c IFCC)
# --------------------------------------------------------------------------

_DEFS: Tuple[Tuple[str, str, float, float, Tuple[str, ...]], ...] = (
    # symbol, dimension, factor, offset, aliases (compared after normalisation)
    ("g/L", "mass_concentration", 1.0, 0.0, ("g/l",)),
    ("g/dL", "mass_concentration", 10.0, 0.0, ("g/dl", "gm/dl")),
    ("mg/dL", "mass_concentration", 0.01, 0.0, ("mg/dl", "mg%")),
    ("mg/L", "mass_concentration", 1e-3, 0.0, ("mg/l",)),
    ("mg/mL", "mass_concentration", 1.0, 0.0, ("mg/ml",)),
    ("ug/mL", "mass_concentration", 1e-3, 0.0, ("ug/ml",)),
    ("ug/dL", "mass_concentration", 1e-5, 0.0, ("ug/dl",)),
    ("ug/L", "mass_concentration", 1e-6, 0.0, ("ug/l",)),
    ("ng/mL", "mass_concentration", 1e-6, 0.0, ("ng/ml",)),
    ("ng/dL", "mass_concentration", 1e-8, 0.0, ("ng/dl",)),
    ("ng/L", "mass_concentration", 1e-9, 0.0, ("ng/l",)),
    ("pg/mL", "mass_concentration", 1e-9, 0.0, ("pg/ml",)),
    ("mol/L", "molar_concentration", 1.0, 0.0, ("mol/l",)),
    ("mmol/L", "molar_concentration", 1e-3, 0.0, ("mmol/l",)),
    ("umol/L", "molar_concentration", 1e-6, 0.0, ("umol/l",)),
    ("nmol/L", "molar_concentration", 1e-9, 0.0, ("nmol/l",)),
    ("pmol/L", "molar_concentration", 1e-12, 0.0, ("pmol/l",)),
    ("Eq/L", "equivalent_concentration", 1.0, 0.0, ("eq/l",)),
    ("mEq/L", "equivalent_concentration", 1e-3, 0.0, ("meq/l",)),
    ("10^9/L", "number_concentration", 1e9, 0.0,
     ("10^9/l", "10e9/l", "giga/l", "10^3/ul", "10e3/ul",
      "k/ul", "thou/ul", "10^3/mm3", "k/mm3", "x10^9/l", "x10^3/ul")),
    ("10^12/L", "number_concentration", 1e12, 0.0,
     ("10^12/l", "10e12/l", "10^6/ul", "10e6/ul", "m/ul", "mil/ul", "10^6/mm3")),
    ("/uL", "number_concentration", 1e6, 0.0, ("/ul", "cells/ul", "/mm3", "cells/mm3", "#/ul")),
    ("/L", "number_concentration", 1.0, 0.0, ("/l", "cells/l")),
    ("U/L", "activity_concentration", 1.0, 0.0, ("u/l", "iu/l", "units/l", "mu/ml", "miu/ml")),
    ("kU/L", "activity_concentration", 1e3, 0.0, ("ku/l", "kiu/l")),
    ("U/mL", "activity_concentration", 1e3, 0.0, ("u/ml", "iu/ml")),
    ("mU/L", "activity_concentration", 1e-3, 0.0, ("mu/l", "miu/l", "uiu/ml", "uu/ml")),
    ("ukat/L", "activity_concentration", 60.0, 0.0, ("ukat/l",)),
    ("%", "fraction", 0.01, 0.0, ("percent", "pct")),
    ("L/L", "fraction", 1.0, 0.0, ("l/l", "fraction")),
    ("1", "dimensionless", 1.0, 0.0, ("ratio", "unitless", "score", "{ratio}", "{score}", "units")),
    ("mmol/mol", "molar_ratio", 1.0, 0.0, ("mmol/mol",)),
    ("Pa", "pressure", 1.0, 0.0, ("pa",)),
    ("kPa", "pressure", 1e3, 0.0, ("kpa",)),
    ("mmHg", "pressure", 133.322387415, 0.0, ("mmhg", "mm hg", "torr")),
    ("cmH2O", "pressure", 98.0665, 0.0, ("cmh2o",)),
    ("/min", "frequency", 1.0, 0.0,
     ("/min", "1/min", "min-1", "bpm", "beats/min", "breaths/min", "insp/min", "per min")),
    ("/h", "frequency", 1.0 / 60.0, 0.0, ("/h", "/hr", "1/h", "per hour")),
    ("degC", "temperature", 1.0, 0.0, ("degc", "°c", "celsius", "deg c", "℃")),
    ("degF", "temperature", 5.0 / 9.0, -32.0 * 5.0 / 9.0, ("degf", "°f", "fahrenheit", "deg f", "℉")),
    ("kg", "mass", 1.0, 0.0, ("kg", "kilogram", "kilograms")),
    ("g", "mass", 1e-3, 0.0, ("g", "gram", "grams")),
    ("mg", "mass", 1e-6, 0.0, ("mg", "milligram", "milligrams")),
    ("lb", "mass", 0.45359237, 0.0, ("lb", "lbs", "pound", "pounds")),
    ("m", "length", 1.0, 0.0, ("meter", "metre", "meters", "metres")),
    ("cm", "length", 0.01, 0.0, ("cm",)),
    ("in", "length", 0.0254, 0.0, ("in", "inch", "inches")),
    ("s", "time", 1.0, 0.0, ("s", "sec", "second", "seconds")),
    ("min", "time", 60.0, 0.0, ("min", "minute", "minutes")),
    ("h", "time", 3600.0, 0.0, ("h", "hr", "hour", "hours")),
    ("L", "volume", 1.0, 0.0, ("l", "liter", "litre")),
    ("mL", "volume", 1e-3, 0.0, ("ml", "cc")),
    ("mL/h", "volume_rate", 1.0, 0.0, ("ml/h", "ml/hr", "cc/h", "cc/hr")),
    ("fL", "volume", 1e-15, 0.0, ("fl", "um3", "µm3", "femtoliter", "femtoliters", "femtolitre")),
    ("pg", "mass", 1e-15, 0.0, ("pg", "picogram", "picograms")),
    ("mL/min/1.73m2", "normalized_clearance", 1.0, 0.0,
     ("ml/min/1.73m2", "ml/min/1.73 m2", "ml/min/1.73m^2", "ml/min/1.73 m^2", "ml/min/1.73m²", "ml/min/1.73 m²")),
    ("mm/h", "sedimentation_rate", 1.0, 0.0, ("mm/h", "mm/hr")),
    ("mOsm/kg", "osmolality", 1.0, 0.0, ("mosm/kg", "mosmol/kg", "mosm/kg h2o")),
    ("L/h", "volume_rate", 1e3, 0.0, ("l/h", "l/hr")),
)

# Deliberately unsupported ambiguous strings: "mm" (millimetre vs millimolar),
# "M"/"mM"/"uM" (case is lost during normalisation, so "mM" would collide with
# "mm"). Bare "m" means metre. Write molar units as mol/L, mmol/L, umol/L.

_AMBIGUOUS_CASE_SENSITIVE = frozenset({"M", "mM", "uM", "nM", "pM", "MM"})

_ALIASES: Dict[str, UnitDef] = {}
_BY_SYMBOL: Dict[str, UnitDef] = {}


def _register_defaults() -> None:
    for symbol, dim, factor, offset, aliases in _DEFS:
        ud = UnitDef(symbol, dim, factor, offset)
        _BY_SYMBOL[symbol] = ud
        for key in (symbol,) + aliases:
            norm = normalize_unit_text(key)
            existing = _ALIASES.get(norm)
            if existing is not None and existing != ud:
                raise RuntimeError(f"unit alias collision: {key!r}")  # pragma: no cover
            _ALIASES[norm] = ud


_MICRO = ("µ", "μ")  # micro sign, greek mu


def normalize_unit_text(text: str) -> str:
    """Normalise spelling of a unit string (not its meaning)."""
    s = str(text).strip()
    for ch in _MICRO:
        s = s.replace(ch, "u")
    s = s.replace("×", "x").replace("*", "^")
    s = s.lower()
    s = re.sub(r"\s+", " ", s)
    s = s.replace("mcg", "ug").replace("mcmol", "umol")
    # "10^9 / l" -> "10^9/l"
    s = re.sub(r"\s*/\s*", "/", s)
    if s.startswith("x ") or (s.startswith("x") and s[1:2].isdigit()):
        s = s.lstrip("x ").strip()
    s = s.replace("10e", "10^") if re.match(r"^10e\d", s) else s
    # drop spaces inside compound symbols but keep "deg c" style aliases working
    compact = s.replace(" ", "")
    return compact


def parse_unit(text: Optional[str]) -> UnitDef:
    """Parse a unit string. Raises :class:`UnitError` if unknown or missing."""
    if text is None or (isinstance(text, str) and text.strip() == ""):
        raise UnitError("unit_missing", "unit is missing")
    if not isinstance(text, str):
        raise UnitError("unit_unknown", f"unit must be a string, got {type(text).__name__}")
    raw = text.strip()
    for ch in _MICRO:
        raw = raw.replace(ch, "u")
    if raw in _AMBIGUOUS_CASE_SENSITIVE:
        raise UnitError("unit_unknown",
                        f"ambiguous unit {text!r} (molar vs metre); write mol/L, mmol/L, umol/L ... instead")
    ud = _ALIASES.get(normalize_unit_text(text))
    if ud is None:
        raise UnitError("unit_unknown", f"unknown unit {text!r}")
    return ud


def known_units() -> Dict[str, str]:
    """Return mapping of canonical unit symbol -> dimension."""
    return {sym: ud.dimension for sym, ud in _BY_SYMBOL.items()}


def _bridge(value_base: float, from_dim: str, to_dim: str, concept: "Concept") -> float:
    """Convert a base-unit value between dimensions using concept constants."""
    if from_dim == to_dim:
        return value_base
    allowed = set(concept.dimensions)
    if from_dim not in allowed or to_dim not in allowed:
        raise UnitError(
            "unit_incompatible",
            f"concept {concept.id!r} does not allow conversion {from_dim} -> {to_dim}",
        )
    # Normalise to molar concentration first.
    if from_dim == "molar_concentration":
        molar = value_base
    elif from_dim == "mass_concentration":
        if not concept.molar_mass:
            raise UnitError("unit_incompatible", f"no molar mass for {concept.id!r}")
        molar = value_base / concept.molar_mass
    elif from_dim == "equivalent_concentration":
        if not concept.valence:
            raise UnitError("unit_incompatible", f"no valence for {concept.id!r}")
        molar = value_base / abs(concept.valence)
    else:
        raise UnitError("unit_incompatible", f"cannot convert {from_dim} -> {to_dim}")

    if to_dim == "molar_concentration":
        return molar
    if to_dim == "mass_concentration":
        if not concept.molar_mass:
            raise UnitError("unit_incompatible", f"no molar mass for {concept.id!r}")
        return molar * concept.molar_mass
    if to_dim == "equivalent_concentration":
        if not concept.valence:
            raise UnitError("unit_incompatible", f"no valence for {concept.id!r}")
        return molar * abs(concept.valence)
    raise UnitError("unit_incompatible", f"cannot convert {from_dim} -> {to_dim}")


def _check_allowed(ud: UnitDef, concept: Optional["Concept"]) -> None:
    if concept is not None and concept.dimensions and ud.dimension not in concept.dimensions:
        raise UnitError(
            "unit_incompatible",
            f"unit {ud.symbol!r} ({ud.dimension}) is not valid for concept {concept.id!r}",
        )


def convert(value: float, from_unit: UnitDef, to_unit: UnitDef,
            concept: Optional["Concept"] = None) -> float:
    """Convert ``value`` between units, honouring concept constraints.

    Without a concept only same-dimension conversion is allowed.
    """
    if not math.isfinite(value):
        raise UnitError("non_finite", "value is not finite")
    _check_allowed(from_unit, concept)
    _check_allowed(to_unit, concept)
    if from_unit == to_unit:
        return value
    base = from_unit.to_base(value)
    if from_unit.dimension != to_unit.dimension:
        if concept is None:
            raise UnitError(
                "unit_incompatible",
                f"cannot convert {from_unit.symbol!r} ({from_unit.dimension}) to "
                f"{to_unit.symbol!r} ({to_unit.dimension}) without a known concept",
            )
        base = _bridge(base, from_unit.dimension, to_unit.dimension, concept)
    out = to_unit.from_base(base)
    if not math.isfinite(out):
        raise UnitError("non_finite", "conversion overflowed")
    return out


def conversion_slope(from_unit: UnitDef, to_unit: UnitDef,
                     concept: Optional["Concept"] = None) -> float:
    """Absolute multiplicative factor applied to *differences* by a conversion."""
    if from_unit == to_unit:
        return 1.0
    a = convert(0.0, from_unit, to_unit, concept)
    b = convert(1.0, from_unit, to_unit, concept)
    return abs(b - a)


_register_defaults()
