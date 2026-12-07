"""Additional edge cases: API objects, tolerances at as_of, settings validation."""
import pytest
from conftest import AS_OF, S, one, rec, run, trend, val

from medtrace import Auditor, Claim, EvidenceRecord


def test_observed_at_tolerance_cannot_reach_past_as_of():
    e = [rec("after", "lactate", 2.4, "mmol/L", "2026-01-01T12:10:00Z")]
    r = one(val("lactate", 2.4, "mmol/L", observed_at=AS_OF), e, observed_at_tolerance_minutes=30)
    assert r.status != S.SUPPORTED
    assert "measured_after_as_of" in r.excluded


def test_dataclass_inputs():
    c = Claim(claim_id="x", concept="potassium", value=5.8, unit="mmol/L")
    e = EvidenceRecord(record_id="r", patient_id="P1", concept="potassium", value=5.8, unit="mmol/L",
                       measured_at="2026-01-01T08:00:00Z", metadata={"lab": "A"})
    rep = Auditor(include_metadata=True).verify(c, [e], patient_id="P1", as_of=AS_OF)
    assert rep[0].status == S.SUPPORTED
    assert rep[0].evidence_used[0]["metadata"] == {"lab": "A"}
    assert Auditor(include_metadata=False).verify(c, [e], patient_id="P1")[0].evidence_used[0].get("metadata") is None
    assert c.to_dict()["concept"] == "potassium" and e.to_dict()["value"] == 5.8


def test_duplicate_claim_ids_warned():
    rep = run([val("potassium", 1, "mmol/L", cid="a"), val("potassium", 2, "mmol/L", cid="a")], [])
    assert any("duplicate claim ids" in w for w in rep.metadata["warnings"])


@pytest.mark.parametrize("kw", [{"precision": "fuzzy"}, {"future_match_policy": "maybe"},
                                {"observed_at_tolerance_minutes": -1},
                                {"observed_at_tolerance_minutes": float("nan")}])
def test_invalid_settings(kw):
    with pytest.raises(ValueError):
        Auditor(**kw)


def test_trend_threshold_validation_and_decrease():
    e = [rec("a", "creatinine", 2.0, "mg/dL", "2026-01-01T01:00:00Z"),
         rec("b", "creatinine", 1.0, "mg/dL", "2026-01-01T02:00:00Z")]
    assert one(trend("creatinine", "decreasing", threshold="abc", unit="mg/dL"), e).status == S.NOT_VERIFIABLE
    assert one(trend("creatinine", "decreasing", threshold=0.5, unit="mg/dL"), e).status == S.SUPPORTED
    assert one(trend("creatinine", "decreasing", threshold=88, unit="umol/L"), e).status == S.SUPPORTED
    assert one(trend("creatinine", "decreasing", threshold=1.5, unit="mg/dL"), e).status == S.CONTRADICTED


def test_tolerance_invalid_string():
    e = [rec("a", "potassium", 5.8, "mmol/L", "2026-01-01T08:00:00Z")]
    assert one(val("potassium", 5.8, "mmol/L", tolerance_rel="ten percent"), e).status == S.NOT_VERIFIABLE


def test_claim_without_concept():
    assert one({"claim_id": "x", "value": 5, "unit": "mmol/L"}, []).status == S.NOT_VERIFIABLE


def test_kind_alias_type_field():
    e = [rec("a", "potassium", 5.8, "mmol/L", "2026-01-01T08:00:00Z")]
    assert one({"type": "value", "concept": "potassium", "value": 5.8, "unit": "mmol/L"}, e).status == S.SUPPORTED
