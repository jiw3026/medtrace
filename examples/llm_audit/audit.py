"""End-to-end audit of LLM answers (run: python examples/llm_audit/audit.py).

Pipeline: synthetic records (patients.json) -> LLM answers (llm_answers.json, produced by an LLM in a separate
session from the records) -> claim extraction (extracted_claims.json, produced by a second LLM call that only saw the
answers and recipes/claim_extraction/prompt.md) -> validation of the extraction -> MedTrace verification.
Extraction problems and verification results are reported separately.
"""
import collections
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "recipes" / "claim_extraction"))
from extract_claims import parse_llm_output  # noqa: E402

from medtrace import Auditor  # noqa: E402


def run(write=True):
    patients = {p["patient_id"]: p for p in json.loads((HERE / "patients.json").read_text())}
    answers = {a["patient_id"]: a["answer"] for a in json.loads((HERE / "llm_answers.json").read_text())}
    extracted = json.loads((HERE / "extracted_claims.json").read_text())
    aud = Auditor()
    rows, ext_stats = [], collections.Counter()
    for item in extracted:
        pid = item["patient_id"]
        p, answer = patients[pid], answers[pid]
        ext = parse_llm_output(json.dumps(item["extraction"]), answer=answer, prefix=f"{pid}-")
        ext_stats["claims_extracted"] += len(ext.claims)
        ext_stats["claims_rejected_by_validator"] += len(ext.rejected)
        ext_stats["sentences_unextracted"] += len(ext.unextracted)
        ext_stats["extraction_errors"] += len(ext.errors)
        rep = aud.verify(ext.claims, p["records"], patient_id=pid, encounter_id=p["encounter_id"], as_of=p["as_of"])
        for r in rep:
            rows.append({"patient_id": pid, "claim_id": r.claim_id, "text": r.claim.get("text"),
                         "status": r.status.value, "rule": r.rule, "flags": r.flags, "reason": r.reason})
        for rj in ext.rejected:
            rows.append({"patient_id": pid, "claim_id": rj["claim"].get("claim_id"), "text": rj["claim"].get("text"),
                         "status": "EXTRACTION_REJECTED", "rule": "-", "flags": [], "reason": rj["why"]})
    status = collections.Counter(r["status"] for r in rows)
    flags = collections.Counter(f for r in rows for f in r["flags"])
    summary = {"patients": len(extracted), "extraction": dict(ext_stats), "verification": dict(status),
               "flags": dict(flags)}
    if write:
        (HERE / "audit_results.json").write_text(json.dumps({"summary": summary, "claims": rows}, indent=1),
                                                encoding="utf-8")
    return summary, rows


if __name__ == "__main__":
    s, rows = run()
    print(json.dumps(s, indent=1))
    for r in rows:
        if r["status"] not in ("SUPPORTED",):
            print(f"{r['patient_id']} {r['claim_id']:12s} {r['status']:22s} {r['text'][:60]!r} | {r['reason'][:110]}")
