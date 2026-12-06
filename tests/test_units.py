import math

import pytest

from medtrace.concepts import ConceptRegistry
from medtrace.units import UnitError, conversion_slope, convert, known_units, normalize_unit_text, parse_unit

REG = ConceptRegistry()


@pytest.mark.parametrize("text,symbol", [
    ("mg/dL", "mg/dL"), ("mg/dl", "mg/dL"), (" MG / DL ", "mg/dL"), ("µmol/L", "umol/L"), ("μmol/L", "umol/L"),
    ("umol/l", "umol/L"), ("mEq/L", "mEq/L"), ("x10^9/L", "10^9/L"), ("10*9/L", "10^9/L"), ("K/uL", "10^9/L"),
    ("10^3/µL", "10^9/L"), ("°C", "degC"), ("°F", "degF"), ("mm Hg", "mmHg"), ("bpm", "/min"), ("%", "%"),
    ("mcg/L", "ug/L"), ("IU/L", "U/L"), ("uIU/mL", "mU/L"), ("ratio", "1"),
])
def test_parse_aliases(text, symbol):
    assert parse_unit(text).symbol == symbol


@pytest.mark.parametrize("bad", ["mm", "mM", "foo", "mg/dL/L", "10^9", "M"])
def test_unknown_units_rejected(bad):
    with pytest.raises(UnitError) as e:
        parse_unit(bad)
    assert e.value.code == "unit_unknown"


@pytest.mark.parametrize("missing", [None, "", "   "])
def test_missing_unit(missing):
    with pytest.raises(UnitError) as e:
        parse_unit(missing)
    assert e.value.code == "unit_missing"


def test_non_string_unit():
    with pytest.raises(UnitError):
        parse_unit(5)


def test_same_dimension_conversion_without_concept():
    assert convert(1.0, parse_unit("g/dL"), parse_unit("g/L")) == pytest.approx(10.0)
    assert convert(100, parse_unit("mg/dL"), parse_unit("g/L")) == pytest.approx(1.0)


def test_cross_dimension_requires_concept():
    with pytest.raises(UnitError) as e:
        convert(99, parse_unit("mg/dL"), parse_unit("mmol/L"))
    assert e.value.code == "unit_incompatible"


@pytest.mark.parametrize("concept,v,fu,tu,expected,rel", [
    ("glucose", 99, "mg/dL", "mmol/L", 5.495, 1e-3),
    ("glucose", 5.5, "mmol/L", "mg/dL", 99.09, 1e-3),
    ("creatinine", 1.0, "mg/dL", "umol/L", 88.4, 1e-3),
    ("calcium", 10.0, "mg/dL", "mmol/L", 2.495, 1e-3),
    ("calcium", 2.5, "mmol/L", "mEq/L", 5.0, 1e-9),
    ("potassium", 4.0, "mEq/L", "mmol/L", 4.0, 1e-12),
    ("hemoglobin", 10.0, "g/dL", "mmol/L", 6.206, 1e-3),
    ("total bilirubin", 1.0, "mg/dL", "umol/L", 17.1, 1e-2),
    ("bun", 14.0, "mg/dL", "mmol/L", 4.998, 1e-3),
    ("temperature", 98.6, "degF", "degC", 37.0, 1e-9),
    ("pco2", 40.0, "mmHg", "kPa", 5.333, 1e-3),
    ("wbc", 12.0, "K/uL", "10^9/L", 12.0, 1e-12),
    ("wbc", 12000, "/uL", "10^9/L", 12.0, 1e-12),
])
def test_concept_conversions(concept, v, fu, tu, expected, rel):
    c = REG.get(concept)
    assert convert(v, parse_unit(fu), parse_unit(tu), c) == pytest.approx(expected, rel=rel)


def test_round_trip():
    c = REG.get("glucose")
    a, b = parse_unit("mg/dL"), parse_unit("mmol/L")
    assert convert(convert(123.4, a, b, c), b, a, c) == pytest.approx(123.4, rel=1e-12)


def test_concept_rejects_invalid_dimension():
    with pytest.raises(UnitError) as e:
        convert(5.0, parse_unit("mg/dL"), parse_unit("mmol/L"), REG.get("potassium"))
    assert e.value.code == "unit_incompatible"
    with pytest.raises(UnitError):
        convert(5.0, parse_unit("%"), parse_unit("%"), REG.get("potassium"))


def test_hba1c_ifcc_not_converted():
    with pytest.raises(UnitError):
        convert(48, parse_unit("mmol/mol"), parse_unit("%"), REG.get("hba1c"))


def test_non_finite_rejected():
    with pytest.raises(UnitError):
        convert(math.inf, parse_unit("g/L"), parse_unit("g/dL"))


def test_slope():
    c = REG.get("temperature")
    assert conversion_slope(parse_unit("degC"), parse_unit("degF"), c) == pytest.approx(1.8)
    assert conversion_slope(parse_unit("g/L"), parse_unit("g/L")) == 1.0


def test_known_units_and_normalize():
    ku = known_units()
    assert ku["mg/dL"] == "mass_concentration"
    assert normalize_unit_text(" x 10^9 / L ") == "10^9/l"
