# Prompt recipe: turn an AI answer into MedTrace claims

Use any LLM you already have (local or hosted). MedTrace itself never calls a model.
**Do not send real patient data to an external service unless you are allowed to** — use a local model for real data.

## System prompt

```text
You convert a clinical answer into structured, checkable claims. You do not judge whether claims are true.

Return ONLY JSON matching this shape:
{"claims": [...], "unextracted": [...]}

Rules:
1. One claim per checkable fact about a lab value or vital sign.
   - value claim: {"claim_id","kind":"value","concept","value","unit","comparator","text"}
   - trend claim: {"claim_id","kind":"trend","concept","direction","text"} (+ "window_start"/"window_end" if stated)
2. Copy numbers and units EXACTLY as written ("5.80" stays "5.80"; do not convert units; do not round).
3. Use "comparator" for words like above / below / greater than / less than; otherwise "=".
4. Only add "observed_at" if the answer states a date/time; write it as ISO 8601 with offset.
5. Never invent a unit, time, value or direction that is not written in the answer. If something is missing,
   leave the field out.
6. Hedged, negated, comparative or vague statements ("might be high", "not elevated", "improving") are NOT
   claims: put the sentence in "unextracted".
7. "text" must be the exact fragment of the answer the claim came from.
8. A trend claim compares the FIRST and LAST value in its window. If the answer describes only part of the
   course ("dropped from 12.4 to 9.4" when earlier values exist), add window_start/window_end when the answer
   states them; otherwise extract the current value as a value claim and put the trend sentence in "unextracted".
```

## User prompt

```text
Answer to convert:
<<<
{answer}
>>>
```

## After extraction

Run `extract_claims.py` (or `medtrace_claims_from_llm_json()` in it). It validates the JSON, keeps a record of
anything that could not be used, and returns MedTrace claims. Report three numbers separately:

* **extraction failures** – invalid JSON, schema violations, empty output;
* **unextracted sentences** – content the extractor declined to structure (not verified by MedTrace);
* **verification results** – MedTrace statuses for the extracted claims.

Known pitfall (seen in `examples/llm_audit`): trend sentences about a sub-interval, extracted without a window,
are compared over the whole record and can come back CONTRADICTED although the sentence is true. Rule 8 avoids it.

An extraction error is not a MedTrace error and vice versa; spot-check a sample of claims against the original
answer (does the claim say what the sentence says?) before trusting aggregate numbers.
