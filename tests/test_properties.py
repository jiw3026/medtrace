"""Property-based tests (Hypothesis) focused on preventing false support."""
import json
import math
from datetime import datetime, timedelta, timezone

import pytest

pytest.importorskip("hypothesis", reason="property-based tests need 'hypothesis' (pip install medtrace[test])")
from hypothesis import HealthCheck, assume, given, settings  # noqa: E402
from hypothesis import strategies as st  # noqa: E402

from medtrace import Auditor, Status, parse_claim_text
from medtrace.concepts import ConceptRegistry
from medtrace.timeutil import parse_timestamp, to_iso
from medtrace.units import convert, parse_unit

AS_OF = datetime(2026, 1, 1, 12, tzinfo=timezone.utc)
SETTINGS = settings(max_examples=300, deadline=None, suppress_health_check=[HealthCheck.too_slow])
finite = st.floats(min_value=-1e6, max_value=1e6, allow_nan=False, allow_infinity=False)
pos = st.floats(min_value=1e-3, max_value=1e5, allow_nan=False, allow_infinity=False)
offsets = st.integers(min_value=-72 * 60, max_value=72 * 60)
REG = ConceptRegistry()
AUD = Auditor()


def iso(minutes_from_asof):
    return to_iso(AS_OF + timedelta(minutes=minutes_from_asof))


def record(rid, value, t, pid="P1", unit="mmol/L", concept="potassium", avail=None):
    return {"record_id": rid, "patient_id": pid, "encounter_id": "E1", "concept": concept, "value": value,
            "unit": unit, "measured_at": t, "available_at": avail}


@SETTINGS
@given(v=finite, c=finite, t=st.integers(-1000, 0))
def test_value_far_from_record_is_never_supported(v, c, t):
    # claim is a 'repr' float; half-ulp of repr is tiny relative to a 1% gap
    assume(abs(c - v) > 0.01 * max(1.0, abs(v)) + 1.0)
    r = AUD.verify([{"concept": "potassium", "value": c, "unit": "mmol/L"}], [record("a", v, iso(t))],
                   patient_id="P1", as_of=AS_OF)[0]
    assert r.status != Status.SUPPORTED


@SETTINGS
@given(v=finite, t=st.integers(-1000, 0))
def test_identical_value_is_supported(v, t):
    r = AUD.verify([{"concept": "potassium", "value": v, "unit": "mmol/L"}], [record("a", v, iso(t))],
                   patient_id="P1", as_of=AS_OF)[0]
    assert r.status == Status.SUPPORTED


@SETTINGS
@given(vals=st.lists(st.tuples(finite, st.integers(-2000, 2000)), min_size=1, max_size=8), c=finite)
def test_other_patient_records_never_support(vals, c):
    ev = [record(f"r{i}", v, iso(t), pid="P2") for i, (v, t) in enumerate(vals)]
    r = AUD.verify([{"concept": "potassium", "value": c, "unit": "mmol/L"}], ev, patient_id="P1", as_of=AS_OF)[0]
    assert r.status == Status.INSUFFICIENT_EVIDENCE


@SETTINGS
@given(vals=st.lists(st.tuples(finite, st.integers(1, 5000)), min_size=1, max_size=8), c=finite,
       policy=st.sampled_from(["contradict", "insufficient"]))
def test_future_only_records_never_support(vals, c, policy):
    ev = [record(f"r{i}", v, iso(t)) for i, (v, t) in enumerate(vals)]
    r = Auditor(future_match_policy=policy).verify([{"concept": "potassium", "value": c, "unit": "mmol/L"}], ev,
                                                   patient_id="P1", as_of=AS_OF)[0]
    assert r.status in (Status.INSUFFICIENT_EVIDENCE, Status.CONTRADICTED)


@SETTINGS
@given(vals=st.lists(st.tuples(finite, st.integers(-3000, 3000), st.sampled_from(["P1", "P2"])),
                     min_size=0, max_size=12),
       c=finite, sel=st.sampled_from([None, "latest", "any", "all"]))
def test_supported_only_uses_valid_evidence(vals, c, sel):
    ev = [record(f"r{i}", v, iso(t), pid=p) for i, (v, t, p) in enumerate(vals)]
    claim = {"concept": "potassium", "value": c, "unit": "mmol/L", "selector": sel}
    r = AUD.verify([claim], ev, patient_id="P1", as_of=AS_OF)[0]
    if r.status == Status.SUPPORTED:
        assert r.evidence_used
        for e in r.evidence_used:
            assert e["patient_id"] == "P1"
            assert e["concept_id"] == "potassium"
            assert parse_timestamp(e["available_at"]) <= AS_OF


@SETTINGS
@given(vals=st.lists(st.tuples(finite, st.integers(-3000, 0)), min_size=1, max_size=10), c=finite,
       data=st.data())
def test_order_invariance(vals, c, data):
    ev = [record(f"r{i}", v, iso(t)) for i, (v, t) in enumerate(vals)]
    claims = [{"concept": "potassium", "value": c, "unit": "mmol/L"},
              {"kind": "trend", "concept": "potassium", "direction": "increasing"}]
    base = [r.status for r in AUD.verify(claims, ev, patient_id="P1", as_of=AS_OF)]
    perm = data.draw(st.permutations(ev))
    assert [r.status for r in AUD.verify(claims, perm, patient_id="P1", as_of=AS_OF)] == base


@SETTINGS
@given(v=pos)
def test_conversion_round_trip(v):
    for concept, a, b in [("glucose", "mg/dL", "mmol/L"), ("creatinine", "mg/dL", "umol/L"),
                          ("calcium", "mmol/L", "mEq/L"), ("temperature", "degC", "degF"),
                          ("wbc", "K/uL", "/uL")]:
        c = REG.get(concept)
        ua, ub = parse_unit(a), parse_unit(b)
        assert math.isclose(convert(convert(v, ua, ub, c), ub, ua, c), v, rel_tol=1e-9, abs_tol=1e-9)


@SETTINGS
@given(v=pos, t=st.integers(-1000, 0))
def test_converted_claim_supported_when_equivalent(v, t):
    v = round(v, 2)
    assume(v > 0)
    mmol = convert(v, parse_unit("mg/dL"), parse_unit("mmol/L"), REG.get("glucose"))
    claim = {"concept": "glucose", "value": repr(mmol), "unit": "mmol/L"}
    r = AUD.verify([claim], [record("a", v, iso(t), unit="mg/dL", concept="glucose")],
                   patient_id="P1", as_of=AS_OF)[0]
    assert r.status == Status.SUPPORTED


junk = st.one_of(st.none(), st.booleans(), st.integers(), st.floats(), st.text(max_size=30),
                 st.lists(st.integers(), max_size=3), st.dictionaries(st.text(max_size=5), st.integers(), max_size=2))
claim_keys = st.sampled_from(["claim_id", "kind", "concept", "value", "unit", "comparator", "observed_at",
                              "window_start", "window_end", "selector", "direction", "threshold", "patient_id",
                              "encounter_id", "text", "tolerance_abs", "trend_method", "metadata", "junk"])
ev_keys = st.sampled_from(["record_id", "patient_id", "encounter_id", "concept", "code", "value", "unit",
                           "measured_at", "available_at", "source", "metadata"])


@settings(max_examples=400, deadline=None)
@given(claims=st.lists(st.one_of(st.dictionaries(claim_keys, junk, max_size=10), st.text(max_size=60), junk),
                       max_size=5),
       ev=st.lists(st.one_of(st.dictionaries(ev_keys, junk, max_size=10), junk), max_size=6),
       pid=st.one_of(st.none(), st.text(max_size=5), st.integers()))
def test_garbage_never_crashes_and_reports_serialise(claims, ev, pid):
    try:
        rep = AUD.verify(claims, ev, patient_id=pid, as_of=AS_OF)
    except TypeError:
        # only allowed for a top-level non-iterable evidence/claims container
        return
    for r in rep:
        assert isinstance(r.status, Status) and r.reason and r.rule
    json.loads(rep.to_json())
    assert "<script" not in rep.to_html().lower().replace("&lt;script", "")
    rep.to_csv()
    rep.summary(print_output=False)


@SETTINGS
@given(st.text(max_size=80))
def test_parser_never_crashes_and_negation_never_parsed(text):
    c, why = parse_claim_text(text)
    assert (c is None) == bool(why)
    c2, _ = parse_claim_text("potassium is not " + text)
    assert c2 is None


@SETTINGS
@given(st.datetimes(min_value=datetime(1900, 1, 2), max_value=datetime(2200, 1, 1)),
       st.integers(min_value=-14 * 60, max_value=14 * 60))
def test_timestamp_round_trip(dt, off):
    aware = dt.replace(tzinfo=timezone(timedelta(minutes=off)))
    assert parse_timestamp(aware.isoformat()) == aware.astimezone(timezone.utc)


@SETTINGS
@given(st.from_regex(r"\A[+-]?(\d{1,4}(\.\d{0,4})?|\.\d{1,4})([eE][+-]?\d{1,4})?\Z"))
def test_numeric_strings_never_crash(s):
    from medtrace.schema import NumberParseError, parse_number
    try:
        r = parse_number(s)
    except NumberParseError:
        return
    assert r is not None and math.isfinite(r[0]) and math.isfinite(r[1]) and r[1] >= 0


@SETTINGS
@given(st.datetimes(), st.integers(min_value=-23 * 60 - 59, max_value=23 * 60 + 59))
def test_any_timestamp_string_never_crashes(dt, off):
    from medtrace.timeutil import TimeParseError
    s = dt.replace(tzinfo=timezone(timedelta(minutes=off))).isoformat()
    try:
        parse_timestamp(s)
    except TimeParseError:
        pass
