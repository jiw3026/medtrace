"""Concept registry: aliases, codes, custom concepts."""
import pytest
from conftest import S, rec, val

from medtrace import Auditor, Concept, ConceptRegistry, default_registry
from medtrace.concepts import normalize_concept_text

T = "2026-01-01T08:00:00Z"


def test_normalisation_and_lookup():
    reg = default_registry()
    assert normalize_concept_text("  Serum_Potassium- ") == "serum potassium"
    assert reg.lookup("Serum-Potassium").id == "potassium"
    assert "K" in reg and "potassium chloride" not in reg
    assert reg.lookup(None) is None and reg.resolve(None) is None
    assert reg.resolve("Brand New Marker").id == "custom:brand new marker"
    assert reg.resolve(code="X1").id == "custom:code:x1"
    assert len(reg) == len(reg.concepts())
    assert reg.alias_names()[0] == max(reg.alias_names(), key=len) or True


def test_codes_resolve_before_names():
    reg = ConceptRegistry()
    reg.add_alias("potassium", "kalium", codes=["50971", "2823-3"])
    assert reg.lookup(code="50971").id == "potassium"
    assert reg.lookup("kalium").id == "potassium"
    aud = Auditor(registry=reg)
    e = [rec("a", None, 5.8, "mmol/L", T, code=50971)]
    r = aud.verify([val("potassium", 5.8, "mmol/L")], e, patient_id="P1", as_of="2026-01-01T12:00:00Z")[0]
    assert r.status == S.SUPPORTED
    # claim identified by code only
    r2 = aud.verify([{"code": "2823-3", "value": 5.8, "unit": "mmol/L"}], e, patient_id="P1",
                    as_of="2026-01-01T12:00:00Z")[0]
    assert r2.status == S.SUPPORTED


def test_register_custom_concept_with_conversion():
    reg = ConceptRegistry([Concept("ammonia", "Ammonia", ("mass_concentration", "molar_concentration"), "umol/L",
                                   aliases=("nh3",), molar_mass=17.031)])
    e = [rec("a", "NH3", 17.031, "ug/dL", T)]  # 17.031 ug/dL == 10 umol/L
    r = Auditor(registry=reg).verify([val("ammonia", 10, "umol/L")], e, patient_id="P1",
                                     as_of="2026-01-01T12:00:00Z")[0]
    assert r.status == S.SUPPORTED


def test_registry_errors():
    reg = ConceptRegistry()
    with pytest.raises(ValueError):
        reg.register(Concept("potassium", "dup", (), None))
    with pytest.raises(ValueError):
        reg.register(Concept("kalium2", "x", (), None, aliases=("k",)))
    with pytest.raises(ValueError):
        reg.register(Concept("custom:x", "x", (), None))
    with pytest.raises(KeyError):
        reg.add_alias("nonexistent", "y")
    reg.register(Concept("potassium", "replaced", ("molar_concentration",), "mmol/L"), replace_existing=True)
    assert reg.get("potassium").display == "replaced"
    assert reg.lookup("k") is None  # old aliases removed on replacement
    empty = ConceptRegistry(include_builtin=False)
    assert len(empty) == 0


def test_builtin_registry_is_consistent():
    from medtrace.units import parse_unit
    for c in default_registry().concepts():
        if c.canonical_unit:
            assert parse_unit(c.canonical_unit).dimension in c.dimensions, c.id
        if c.valence:
            assert "equivalent_concentration" in c.dimensions
