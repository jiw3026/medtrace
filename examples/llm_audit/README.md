# Auditing LLM answers end to end (synthetic patients)

| step | file | produced by |
|---|---|---|
| 1. records | `patients.json` | `make_patients.py` (20 synthetic patients, 336 lab records, 23 results reported after the answer time, one record per patient from an older admission) |
| 2. AI answers | `llm_answers.json` | an LLM (Claude, Anthropic) in a separate session, asked for a lab handoff summary as of `as_of`; it saw the records, not MedTrace |
| 3. claim extraction | `extracted_claims.json` | a second LLM session that saw only the answers and `recipes/claim_extraction/prompt.md` |
| 4. audit | `audit.py` → `audit_results.json` | extraction validator + MedTrace |

Any LLM can play the roles of steps 2 and 3; the files are committed so the example runs offline.

## Results (this run)

* **Extraction:** 168 claims extracted, 0 rejected by the validator, 28 sentences left unextracted (peaks, ranges,
  vague wording), 0 malformed outputs. The extractor deviated from the schema once systematically: it wrote trend
  directions as `up`/`down` instead of `increasing`/`decreasing` (MedTrace accepts both).
* **Verification:** 162 SUPPORTED, 3 CONTRADICTED, 1 INSUFFICIENT_EVIDENCE, 2 NOT_VERIFIABLE; 19 trend results
  flagged NON_MONOTONIC.
* **Independent check of SUPPORTED value claims:** all 102 SUPPORTED value claims were re-checked with a separate
  few-line reference (latest available record in the current admission, or the record at the stated time): 102/102
  agree, i.e. no false support found in this run.
* **Manual review of the non-supported results:**
  * 3 × CONTRADICTED trend claims (SP008 haemoglobin, SP009 creatinine, SP019 creatinine) are **representation
    errors, not LLM errors**: the answer described a sub-interval ("dropped from 12.4 to 9.4"), but the extracted
    trend claim had no window, so MedTrace compared the first and last values of the whole admission, as its rules
    say. To a user these are false alarms. Mitigation now: give trend claims a window; planned for v0.1.1: trend
    claims anchored on stated start/end values.
  * 1 × INSUFFICIENT_EVIDENCE: "up from 3.5 to 3.6" — the change is within reporting precision (correctly ambiguous).
  * 2 × NOT_VERIFIABLE: "stable/steady" without a threshold (by design).

The LLM in this run was accurate on numbers and timing (it respected the report times). The example shows the
workflow and the failure modes of the *pipeline*; it is not an evaluation of the LLM. Use the
[benchmark](../../benchmark) for controlled error rates.
