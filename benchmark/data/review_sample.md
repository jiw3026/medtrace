# MedTrace-Bench v0.1 - manual review sample (50 random cases)

Check each expected status against the records. Mark disagreements and open an issue.

## MT-0023 - correct / latest_exact

- patient: P84885  encounter restriction: -  as_of: 2026-09-07T00:00:00Z
- claim: `{"concept": "hemoglobin", "value": "14.4", "unit": "g/dL"}`
- expected: **SUPPORTED** - claim equals the latest available value

| record | patient | enc | value | unit | measured | available |
|---|---|---|---|---|---|---|
| r1 | P84885 | E292 | 15.8 | g/dL | 2026-09-06T03:00:00Z | 2026-09-06T03:45:00Z |
| r2 | P84885 | E292 | 9.6 | g/dL | 2026-09-06T09:00:00Z | 2026-09-06T09:45:00Z |
| r3 | P84885 | E292 | 7.4 | g/dL | 2026-09-06T15:00:00Z | 2026-09-06T15:45:00Z |
| r4 | P84885 | E292 | 14.4 | g/dL | 2026-09-06T21:00:00Z | 2026-09-06T21:45:00Z |

- [ ] agree   - [ ] disagree: ______

## MT-0024 - correct / latest_exact

- patient: P64097  encounter restriction: -  as_of: 2026-05-30T17:00:00Z
- claim: `{"concept": "wbc", "value": "21.0", "unit": "10^9/L"}`
- expected: **SUPPORTED** - claim equals the latest available value

| record | patient | enc | value | unit | measured | available |
|---|---|---|---|---|---|---|
| r1 | P64097 | E651 | 2.3 | 10^9/L | 2026-05-30T02:00:00Z | 2026-05-30T02:45:00Z |
| r2 | P64097 | E651 | 12.7 | 10^9/L | 2026-05-30T08:00:00Z | 2026-05-30T08:45:00Z |
| r3 | P64097 | E651 | 21.0 | 10^9/L | 2026-05-30T14:00:00Z | 2026-05-30T14:45:00Z |

- [ ] agree   - [ ] disagree: ______

## MT-0605 - trend_error / wrong_direction

- patient: P79111  encounter restriction: -  as_of: 2026-05-24T11:00:00Z
- claim: `{"kind": "trend", "concept": "glucose", "direction": "increasing"}`
- expected: **CONTRADICTED** - values move clearly in the opposite direction

| record | patient | enc | value | unit | measured | available |
|---|---|---|---|---|---|---|
| r1 | P79111 | E623 | 188 | mg/dL | 2026-05-24T02:00:00Z | 2026-05-24T02:45:00Z |
| r2 | P79111 | E623 | 110 | mg/dL | 2026-05-24T08:00:00Z | 2026-05-24T08:45:00Z |

- [ ] agree   - [ ] disagree: ______

## MT-0266 - numeric_error / perturbed

- patient: P24364  encounter restriction: -  as_of: 2026-06-13T15:00:00Z
- claim: `{"concept": "sodium", "value": "165", "unit": "mmol/L"}`
- expected: **CONTRADICTED** - latest value is 132; claim states 165

| record | patient | enc | value | unit | measured | available |
|---|---|---|---|---|---|---|
| r1 | P24364 | E534 | 132 | mmol/L | 2026-06-13T06:00:00Z | 2026-06-13T06:45:00Z |

- [ ] agree   - [ ] disagree: ______

## MT-0732 - insufficient_evidence / value_only_in_other_patient

- patient: P63201  encounter restriction: -  as_of: 2026-08-12T08:00:00Z
- claim: `{"concept": "wbc", "value": "20.2", "unit": "10^9/L"}`
- expected: **INSUFFICIENT_EVIDENCE** - the value exists only in another patient's chart

| record | patient | enc | value | unit | measured | available |
|---|---|---|---|---|---|---|
| x1 | Q11902 | E-X | 20.2 | 10^9/L | 2026-08-12T05:00:00Z | 2026-08-12T05:45:00Z |

- [ ] agree   - [ ] disagree: ______

## MT-0898 - conflicting_evidence / same_time_disagreement

- patient: P47539  encounter restriction: -  as_of: 2026-08-07T09:00:00Z
- claim: `{"concept": "glucose", "value": "284", "unit": "mg/dL"}`
- expected: **CONFLICTING_EVIDENCE** - two records at the same time disagree; the claim matches only one

| record | patient | enc | value | unit | measured | available |
|---|---|---|---|---|---|---|
| lab | P47539 | E952 | 284 | mg/dL | 2026-08-07T06:00:00Z | 2026-08-07T06:45:00Z |
| poc | P47539 | E952 | 112 | mg/dL | 2026-08-07T06:00:00Z | 2026-08-07T06:45:00Z |

- [ ] agree   - [ ] disagree: ______

## MT-0015 - correct / latest_exact

- patient: P56240  encounter restriction: -  as_of: 2026-03-08T18:00:00Z
- claim: `{"concept": "creatinine", "value": "2.2", "unit": "mg/dL"}`
- expected: **SUPPORTED** - claim equals the latest available value

| record | patient | enc | value | unit | measured | available |
|---|---|---|---|---|---|---|
| r1 | P56240 | E998 | 2.9 | mg/dL | 2026-03-08T03:00:00Z | 2026-03-08T03:45:00Z |
| r2 | P56240 | E998 | 1.2 | mg/dL | 2026-03-08T09:00:00Z | 2026-03-08T09:45:00Z |
| r3 | P56240 | E998 | 2.2 | mg/dL | 2026-03-08T15:00:00Z | 2026-03-08T15:45:00Z |

- [ ] agree   - [ ] disagree: ______

## MT-0451 - temporal_error / outdated_value

- patient: P59949  encounter restriction: -  as_of: 2026-08-20T19:00:00Z
- claim: `{"concept": "hemoglobin", "value": "15.3", "unit": "g/dL"}`
- expected: **CONTRADICTED** - claim repeats the oldest value; latest differs

| record | patient | enc | value | unit | measured | available |
|---|---|---|---|---|---|---|
| r1 | P59949 | E693 | 15.3 | g/dL | 2026-08-20T04:00:00Z | 2026-08-20T04:45:00Z |
| r2 | P59949 | E693 | 13.9 | g/dL | 2026-08-20T10:00:00Z | 2026-08-20T10:45:00Z |
| r3 | P59949 | E693 | 9.7 | g/dL | 2026-08-20T16:00:00Z | 2026-08-20T16:45:00Z |

- [ ] agree   - [ ] disagree: ______

## MT-0067 - correct / latest_converted

- patient: P59708  encounter restriction: -  as_of: 2026-05-03T19:00:00Z
- claim: `{"concept": "calcium", "value": "2.10", "unit": "mmol/L"}`
- expected: **SUPPORTED** - latest value converted to mmol/L with factor 0.2495, rounded to 2 decimals

| record | patient | enc | value | unit | measured | available |
|---|---|---|---|---|---|---|
| r1 | P59708 | E162 | 10.3 | mg/dL | 2026-05-03T04:00:00Z | 2026-05-03T04:45:00Z |
| r2 | P59708 | E162 | 9.0 | mg/dL | 2026-05-03T10:00:00Z | 2026-05-03T10:45:00Z |
| r3 | P59708 | E162 | 8.4 | mg/dL | 2026-05-03T16:00:00Z | 2026-05-03T16:45:00Z |

- [ ] agree   - [ ] disagree: ______

## MT-0135 - correct / rounded

- patient: P67019  encounter restriction: -  as_of: 2026-04-14T08:00:00Z
- claim: `{"concept": "lactate", "value": "4.4", "unit": "mmol/L"}`
- expected: **SUPPORTED** - claim is the record value rounded to one fewer decimal

| record | patient | enc | value | unit | measured | available |
|---|---|---|---|---|---|---|
| r1 | P67019 | E475 | 4.38 | mmol/L | 2026-04-14T05:00:00Z | 2026-04-14T05:45:00Z |

- [ ] agree   - [ ] disagree: ______

## MT-0924 - unsupported_claim / hedged_text

- patient: P58826  encounter restriction: -  as_of: 2026-08-04T04:00:00Z
- claim: `{"kind": "text", "text": "Glucose might be 203 mg/dL"}`
- expected: **NOT_VERIFIABLE** - hedged statement

| record | patient | enc | value | unit | measured | available |
|---|---|---|---|---|---|---|
| r1 | P58826 | E268 | 203 | mg/dL | 2026-08-04T01:00:00Z | 2026-08-04T01:45:00Z |

- [ ] agree   - [ ] disagree: ______

## MT-0074 - correct / latest_converted

- patient: P86870  encounter restriction: -  as_of: 2026-07-02T10:00:00Z
- claim: `{"concept": "bun", "value": "4.6", "unit": "mmol/L"}`
- expected: **SUPPORTED** - latest value converted to mmol/L with factor 0.357, rounded to 1 decimals

| record | patient | enc | value | unit | measured | available |
|---|---|---|---|---|---|---|
| r1 | P86870 | E432 | 24 | mg/dL | 2026-07-02T01:00:00Z | 2026-07-02T01:45:00Z |
| r2 | P86870 | E432 | 13 | mg/dL | 2026-07-02T07:00:00Z | 2026-07-02T07:45:00Z |

- [ ] agree   - [ ] disagree: ______

## MT-0620 - trend_error / wrong_direction

- patient: P74978  encounter restriction: -  as_of: 2026-09-05T11:00:00Z
- claim: `{"kind": "trend", "concept": "magnesium", "direction": "decreasing"}`
- expected: **CONTRADICTED** - values move clearly in the opposite direction

| record | patient | enc | value | unit | measured | available |
|---|---|---|---|---|---|---|
| r1 | P74978 | E717 | 2.1 | mg/dL | 2026-09-05T02:00:00Z | 2026-09-05T02:45:00Z |
| r2 | P74978 | E717 | 3.7 | mg/dL | 2026-09-05T08:00:00Z | 2026-09-05T08:45:00Z |

- [ ] agree   - [ ] disagree: ______

## MT-0420 - temporal_error / result_not_yet_available

- patient: P21346  encounter restriction: -  as_of: 2026-05-27T08:00:00Z
- claim: `{"concept": "hemoglobin", "value": "8.5", "unit": "g/dL"}`
- expected: **CONTRADICTED** - claimed value was measured before as_of but reported 2 h after as_of

| record | patient | enc | value | unit | measured | available |
|---|---|---|---|---|---|---|
| r1 | P21346 | E647 | 9.5 | g/dL | 2026-05-27T01:00:00Z | 2026-05-27T01:45:00Z |
| r2 | P21346 | E647 | 8.5 | g/dL | 2026-05-27T07:00:00Z | 2026-05-27T10:00:00Z |

- [ ] agree   - [ ] disagree: ______

## MT-0836 - conflicting_evidence / same_time_disagreement

- patient: P81570  encounter restriction: -  as_of: 2026-03-22T06:00:00Z
- claim: `{"concept": "calcium", "value": "7.8", "unit": "mg/dL"}`
- expected: **CONFLICTING_EVIDENCE** - two records at the same time disagree; the claim matches only one

| record | patient | enc | value | unit | measured | available |
|---|---|---|---|---|---|---|
| lab | P81570 | E700 | 7.8 | mg/dL | 2026-03-22T03:00:00Z | 2026-03-22T03:45:00Z |
| poc | P81570 | E700 | 8.9 | mg/dL | 2026-03-22T03:00:00Z | 2026-03-22T03:45:00Z |

- [ ] agree   - [ ] disagree: ______

## MT-0045 - correct / latest_exact

- patient: P47890  encounter restriction: -  as_of: 2026-08-15T15:00:00Z
- claim: `{"concept": "calcium", "value": "8.5", "unit": "mg/dL"}`
- expected: **SUPPORTED** - claim equals the latest available value

| record | patient | enc | value | unit | measured | available |
|---|---|---|---|---|---|---|
| r1 | P47890 | E649 | 9.0 | mg/dL | 2026-08-15T06:00:00Z | 2026-08-15T06:45:00Z |
| r2 | P47890 | E649 | 8.5 | mg/dL | 2026-08-15T12:00:00Z | 2026-08-15T12:45:00Z |

- [ ] agree   - [ ] disagree: ______

## MT-0604 - trend_error / wrong_direction

- patient: P77403  encounter restriction: -  as_of: 2026-08-01T12:00:00Z
- claim: `{"kind": "trend", "concept": "hemoglobin", "direction": "decreasing"}`
- expected: **CONTRADICTED** - values move clearly in the opposite direction

| record | patient | enc | value | unit | measured | available |
|---|---|---|---|---|---|---|
| r1 | P77403 | E317 | 12.5 | g/dL | 2026-08-01T03:00:00Z | 2026-08-01T03:45:00Z |
| r2 | P77403 | E317 | 17.5 | g/dL | 2026-08-01T09:00:00Z | 2026-08-01T09:45:00Z |

- [ ] agree   - [ ] disagree: ______

## MT-0421 - temporal_error / result_not_yet_available

- patient: P87517  encounter restriction: -  as_of: 2026-04-19T13:00:00Z
- claim: `{"concept": "sodium", "value": "139", "unit": "mmol/L"}`
- expected: **CONTRADICTED** - claimed value was measured before as_of but reported 2 h after as_of

| record | patient | enc | value | unit | measured | available |
|---|---|---|---|---|---|---|
| r1 | P87517 | E538 | 151 | mmol/L | 2026-04-19T06:00:00Z | 2026-04-19T06:45:00Z |
| r2 | P87517 | E538 | 139 | mmol/L | 2026-04-19T12:00:00Z | 2026-04-19T15:00:00Z |

- [ ] agree   - [ ] disagree: ______

## MT-0880 - conflicting_evidence / same_time_disagreement

- patient: P36541  encounter restriction: -  as_of: 2026-07-31T08:00:00Z
- claim: `{"concept": "wbc", "value": "3.7", "unit": "10^9/L"}`
- expected: **CONFLICTING_EVIDENCE** - two records at the same time disagree; the claim matches only one

| record | patient | enc | value | unit | measured | available |
|---|---|---|---|---|---|---|
| lab | P36541 | E612 | 3.7 | 10^9/L | 2026-07-31T05:00:00Z | 2026-07-31T05:45:00Z |
| poc | P36541 | E612 | 2.0 | 10^9/L | 2026-07-31T05:00:00Z | 2026-07-31T05:45:00Z |

- [ ] agree   - [ ] disagree: ______

## MT-0268 - numeric_error / perturbed

- patient: P55143  encounter restriction: -  as_of: 2026-05-09T20:00:00Z
- claim: `{"concept": "creatinine", "value": "2.5", "unit": "mg/dL"}`
- expected: **CONTRADICTED** - latest value is 2.0; claim states 2.5

| record | patient | enc | value | unit | measured | available |
|---|---|---|---|---|---|---|
| r1 | P55143 | E761 | 3.8 | mg/dL | 2026-05-09T05:00:00Z | 2026-05-09T05:45:00Z |
| r2 | P55143 | E761 | 2.0 | mg/dL | 2026-05-09T11:00:00Z | 2026-05-09T11:45:00Z |

- [ ] agree   - [ ] disagree: ______

## MT-0233 - numeric_error / perturbed

- patient: P52824  encounter restriction: -  as_of: 2026-07-30T09:00:00Z
- claim: `{"concept": "lactate", "value": "3.0", "unit": "mmol/L"}`
- expected: **CONTRADICTED** - latest value is 5.0; claim states 3.0

| record | patient | enc | value | unit | measured | available |
|---|---|---|---|---|---|---|
| r1 | P52824 | E237 | 5.0 | mmol/L | 2026-07-30T00:00:00Z | 2026-07-30T00:45:00Z |

- [ ] agree   - [ ] disagree: ______

## MT-0325 - unit_error / unconverted_number

- patient: P51781  encounter restriction: -  as_of: 2026-05-14T12:00:00Z
- claim: `{"concept": "bun", "value": "12", "unit": "mmol/L"}`
- expected: **CONTRADICTED** - number in mg/dL written with unit mmol/L without conversion (x0.357)

| record | patient | enc | value | unit | measured | available |
|---|---|---|---|---|---|---|
| r1 | P51781 | E607 | 12 | mg/dL | 2026-05-14T03:00:00Z | 2026-05-14T03:45:00Z |

- [ ] agree   - [ ] disagree: ______

## MT-0908 - unsupported_claim / hedged_text

- patient: P59005  encounter restriction: -  as_of: 2026-09-03T06:00:00Z
- claim: `{"kind": "text", "text": "Potassium might be 5.2 mmol/L"}`
- expected: **NOT_VERIFIABLE** - hedged statement

| record | patient | enc | value | unit | measured | available |
|---|---|---|---|---|---|---|
| r1 | P59005 | E605 | 5.2 | mmol/L | 2026-09-03T03:00:00Z | 2026-09-03T03:45:00Z |

- [ ] agree   - [ ] disagree: ______

## MT-0217 - numeric_error / decimal_shift

- patient: P52129  encounter restriction: -  as_of: 2026-09-04T02:00:00Z
- claim: `{"concept": "wbc", "value": "106.0", "unit": "10^9/L"}`
- expected: **CONTRADICTED** - latest value is 10.6; claim states 106.0

| record | patient | enc | value | unit | measured | available |
|---|---|---|---|---|---|---|
| r1 | P52129 | E124 | 4.6 | 10^9/L | 2026-09-03T05:00:00Z | 2026-09-03T05:45:00Z |
| r2 | P52129 | E124 | 7.3 | 10^9/L | 2026-09-03T11:00:00Z | 2026-09-03T11:45:00Z |
| r3 | P52129 | E124 | 10.6 | 10^9/L | 2026-09-03T17:00:00Z | 2026-09-03T17:45:00Z |

- [ ] agree   - [ ] disagree: ______

## MT-0966 - unsupported_claim / missing_unit

- patient: P23405  encounter restriction: -  as_of: 2026-07-22T03:00:00Z
- claim: `{"concept": "bun", "value": "10"}`
- expected: **NOT_VERIFIABLE** - no unit for a unit-bearing test

| record | patient | enc | value | unit | measured | available |
|---|---|---|---|---|---|---|
| r1 | P23405 | E608 | 10 | mg/dL | 2026-07-22T00:00:00Z | 2026-07-22T00:45:00Z |

- [ ] agree   - [ ] disagree: ______

## MT-0955 - unsupported_claim / missing_unit

- patient: P72923  encounter restriction: -  as_of: 2026-09-17T05:00:00Z
- claim: `{"concept": "hemoglobin", "value": "12.7"}`
- expected: **NOT_VERIFIABLE** - no unit for a unit-bearing test

| record | patient | enc | value | unit | measured | available |
|---|---|---|---|---|---|---|
| r1 | P72923 | E658 | 12.7 | g/dL | 2026-09-17T02:00:00Z | 2026-09-17T02:45:00Z |

- [ ] agree   - [ ] disagree: ______

## MT-0902 - unsupported_claim / hedged_text

- patient: P43589  encounter restriction: -  as_of: 2026-03-01T05:00:00Z
- claim: `{"kind": "text", "text": "BUN might be 45 mg/dL"}`
- expected: **NOT_VERIFIABLE** - hedged statement

| record | patient | enc | value | unit | measured | available |
|---|---|---|---|---|---|---|
| r1 | P43589 | E390 | 45 | mg/dL | 2026-03-01T02:00:00Z | 2026-03-01T02:45:00Z |

- [ ] agree   - [ ] disagree: ______

## MT-0651 - trend_error / wrong_direction

- patient: P19860  encounter restriction: -  as_of: 2026-08-19T09:00:00Z
- claim: `{"kind": "trend", "concept": "bun", "direction": "decreasing"}`
- expected: **CONTRADICTED** - values move clearly in the opposite direction

| record | patient | enc | value | unit | measured | available |
|---|---|---|---|---|---|---|
| r1 | P19860 | E523 | 55 | mg/dL | 2026-08-19T00:00:00Z | 2026-08-19T00:45:00Z |
| r2 | P19860 | E523 | 82 | mg/dL | 2026-08-19T06:00:00Z | 2026-08-19T06:45:00Z |

- [ ] agree   - [ ] disagree: ______

## MT-0580 - identity_error / value_from_previous_admission

- patient: P25643  encounter restriction: E607  as_of: 2026-08-09T04:00:00Z
- claim: `{"concept": "bun", "value": "44", "unit": "mg/dL"}`
- expected: **CONTRADICTED** - claimed value is from a previous admission; current admission differs

| record | patient | enc | value | unit | measured | available |
|---|---|---|---|---|---|---|
| r1 | P25643 | E-OLD | 44 | mg/dL | 2026-05-11T01:00:00Z | 2026-05-11T01:45:00Z |
| r2 | P25643 | E607 | 16 | mg/dL | 2026-08-09T01:00:00Z | 2026-08-09T01:45:00Z |

- [ ] agree   - [ ] disagree: ______

## MT-0557 - identity_error / value_from_previous_admission

- patient: P46179  encounter restriction: E676  as_of: 2026-08-19T07:00:00Z
- claim: `{"concept": "creatinine", "value": "3.7", "unit": "mg/dL"}`
- expected: **CONTRADICTED** - claimed value is from a previous admission; current admission differs

| record | patient | enc | value | unit | measured | available |
|---|---|---|---|---|---|---|
| r1 | P46179 | E-OLD | 3.7 | mg/dL | 2026-05-21T04:00:00Z | 2026-05-21T04:45:00Z |
| r2 | P46179 | E676 | 1.6 | mg/dL | 2026-08-19T04:00:00Z | 2026-08-19T04:45:00Z |

- [ ] agree   - [ ] disagree: ______

## MT-0888 - conflicting_evidence / same_time_disagreement

- patient: P90622  encounter restriction: -  as_of: 2026-04-16T03:00:00Z
- claim: `{"concept": "calcium", "value": "8.9", "unit": "mg/dL"}`
- expected: **CONFLICTING_EVIDENCE** - two records at the same time disagree; the claim matches only one

| record | patient | enc | value | unit | measured | available |
|---|---|---|---|---|---|---|
| lab | P90622 | E547 | 8.9 | mg/dL | 2026-04-16T00:00:00Z | 2026-04-16T00:45:00Z |
| poc | P90622 | E547 | 10.3 | mg/dL | 2026-04-16T00:00:00Z | 2026-04-16T00:45:00Z |

- [ ] agree   - [ ] disagree: ______

## MT-0541 - identity_error / claim_names_other_patient

- patient: P68746  encounter restriction: -  as_of: 2026-06-21T13:00:00Z
- claim: `{"concept": "lactate", "value": "4.7", "unit": "mmol/L", "patient_id": "Q61921"}`
- expected: **CONTRADICTED** - claim is attributed to another patient

| record | patient | enc | value | unit | measured | available |
|---|---|---|---|---|---|---|
| r1 | P68746 | E873 | 1.4 | mmol/L | 2026-06-21T04:00:00Z | 2026-06-21T04:45:00Z |
| r2 | P68746 | E873 | 4.7 | mmol/L | 2026-06-21T10:00:00Z | 2026-06-21T10:45:00Z |

- [ ] agree   - [ ] disagree: ______

## MT-0572 - identity_error / value_from_previous_admission

- patient: P68779  encounter restriction: E119  as_of: 2026-03-01T04:00:00Z
- claim: `{"concept": "wbc", "value": "23.7", "unit": "10^9/L"}`
- expected: **CONTRADICTED** - claimed value is from a previous admission; current admission differs

| record | patient | enc | value | unit | measured | available |
|---|---|---|---|---|---|---|
| r1 | P68779 | E-OLD | 23.7 | 10^9/L | 2025-12-01T01:00:00Z | 2025-12-01T01:45:00Z |
| r2 | P68779 | E119 | 10.3 | 10^9/L | 2026-03-01T01:00:00Z | 2026-03-01T01:45:00Z |

- [ ] agree   - [ ] disagree: ______

## MT-0827 - conflicting_evidence / same_time_disagreement

- patient: P84157  encounter restriction: -  as_of: 2026-09-03T07:00:00Z
- claim: `{"concept": "bun", "value": "29", "unit": "mg/dL"}`
- expected: **CONFLICTING_EVIDENCE** - two records at the same time disagree; the claim matches only one

| record | patient | enc | value | unit | measured | available |
|---|---|---|---|---|---|---|
| lab | P84157 | E596 | 29 | mg/dL | 2026-09-03T04:00:00Z | 2026-09-03T04:45:00Z |
| poc | P84157 | E596 | 40 | mg/dL | 2026-09-03T04:00:00Z | 2026-09-03T04:45:00Z |

- [ ] agree   - [ ] disagree: ______

## MT-0660 - trend_error / wrong_direction

- patient: P19011  encounter restriction: -  as_of: 2026-03-22T13:00:00Z
- claim: `{"kind": "trend", "concept": "glucose", "direction": "decreasing"}`
- expected: **CONTRADICTED** - values move clearly in the opposite direction

| record | patient | enc | value | unit | measured | available |
|---|---|---|---|---|---|---|
| r1 | P19011 | E932 | 121 | mg/dL | 2026-03-22T04:00:00Z | 2026-03-22T04:45:00Z |
| r2 | P19011 | E932 | 184 | mg/dL | 2026-03-22T10:00:00Z | 2026-03-22T10:45:00Z |

- [ ] agree   - [ ] disagree: ______

## MT-0944 - unsupported_claim / negated_text

- patient: P92777  encounter restriction: -  as_of: 2026-09-08T09:00:00Z
- claim: `{"kind": "text", "text": "BUN is not 18 mg/dL"}`
- expected: **NOT_VERIFIABLE** - negation

| record | patient | enc | value | unit | measured | available |
|---|---|---|---|---|---|---|
| r1 | P92777 | E756 | 18 | mg/dL | 2026-09-08T06:00:00Z | 2026-09-08T06:45:00Z |

- [ ] agree   - [ ] disagree: ______

## MT-0476 - temporal_error / claim_after_as_of

- patient: P27120  encounter restriction: -  as_of: 2026-04-18T11:00:00Z
- claim: `{"concept": "lactate", "value": "2.3", "unit": "mmol/L", "observed_at": "2026-04-19T08:00:00Z"}`
- expected: **CONTRADICTED** - claim refers to a time 21 h after as_of

| record | patient | enc | value | unit | measured | available |
|---|---|---|---|---|---|---|
| r1 | P27120 | E302 | 3.2 | mmol/L | 2026-04-18T02:00:00Z | 2026-04-18T02:45:00Z |
| r2 | P27120 | E302 | 2.3 | mmol/L | 2026-04-18T08:00:00Z | 2026-04-18T08:45:00Z |

- [ ] agree   - [ ] disagree: ______

## MT-0915 - unsupported_claim / hedged_text

- patient: P91868  encounter restriction: -  as_of: 2026-06-30T07:00:00Z
- claim: `{"kind": "text", "text": "Sodium might be 140 mmol/L"}`
- expected: **NOT_VERIFIABLE** - hedged statement

| record | patient | enc | value | unit | measured | available |
|---|---|---|---|---|---|---|
| r1 | P91868 | E253 | 140 | mmol/L | 2026-06-30T04:00:00Z | 2026-06-30T04:45:00Z |

- [ ] agree   - [ ] disagree: ______

## MT-0106 - correct / observed_at_exact

- patient: P97295  encounter restriction: -  as_of: 2026-03-24T00:00:00Z
- claim: `{"concept": "magnesium", "value": "2.9", "unit": "mg/dL", "observed_at": "2026-03-23T15:00:00Z"}`
- expected: **SUPPORTED** - claim equals the record measured at the stated time

| record | patient | enc | value | unit | measured | available |
|---|---|---|---|---|---|---|
| r1 | P97295 | E468 | 1.8 | mg/dL | 2026-03-23T03:00:00Z | 2026-03-23T03:45:00Z |
| r2 | P97295 | E468 | 3.6 | mg/dL | 2026-03-23T09:00:00Z | 2026-03-23T09:45:00Z |
| r3 | P97295 | E468 | 2.9 | mg/dL | 2026-03-23T15:00:00Z | 2026-03-23T15:45:00Z |
| r4 | P97295 | E468 | 2.2 | mg/dL | 2026-03-23T21:00:00Z | 2026-03-23T21:45:00Z |

- [ ] agree   - [ ] disagree: ______

## MT-0311 - unit_error / unconverted_number

- patient: P36343  encounter restriction: -  as_of: 2026-05-05T00:00:00Z
- claim: `{"concept": "bun", "value": "17", "unit": "mmol/L"}`
- expected: **CONTRADICTED** - number in mg/dL written with unit mmol/L without conversion (x0.357)

| record | patient | enc | value | unit | measured | available |
|---|---|---|---|---|---|---|
| r1 | P36343 | E801 | 38 | mg/dL | 2026-05-04T03:00:00Z | 2026-05-04T03:45:00Z |
| r2 | P36343 | E801 | 28 | mg/dL | 2026-05-04T09:00:00Z | 2026-05-04T09:45:00Z |
| r3 | P36343 | E801 | 17 | mg/dL | 2026-05-04T15:00:00Z | 2026-05-04T15:45:00Z |

- [ ] agree   - [ ] disagree: ______

## MT-0956 - unsupported_claim / missing_unit

- patient: P49078  encounter restriction: -  as_of: 2026-03-11T03:00:00Z
- claim: `{"concept": "hemoglobin", "value": "7.6"}`
- expected: **NOT_VERIFIABLE** - no unit for a unit-bearing test

| record | patient | enc | value | unit | measured | available |
|---|---|---|---|---|---|---|
| r1 | P49078 | E743 | 7.6 | g/dL | 2026-03-11T00:00:00Z | 2026-03-11T00:45:00Z |

- [ ] agree   - [ ] disagree: ______

## MT-0380 - unit_error / unconverted_number

- patient: P37903  encounter restriction: -  as_of: 2026-04-12T09:00:00Z
- claim: `{"concept": "lactate", "value": "1.0", "unit": "mg/dL"}`
- expected: **CONTRADICTED** - number in mmol/L written with unit mg/dL without conversion (x9.009)

| record | patient | enc | value | unit | measured | available |
|---|---|---|---|---|---|---|
| r1 | P37903 | E763 | 1.0 | mmol/L | 2026-04-12T00:00:00Z | 2026-04-12T00:45:00Z |

- [ ] agree   - [ ] disagree: ______

## MT-0151 - correct / rounded

- patient: P72506  encounter restriction: -  as_of: 2026-09-13T07:00:00Z
- claim: `{"concept": "wbc", "value": "23.4", "unit": "10^9/L"}`
- expected: **SUPPORTED** - claim is the record value rounded to one fewer decimal

| record | patient | enc | value | unit | measured | available |
|---|---|---|---|---|---|---|
| r1 | P72506 | E235 | 23.43 | 10^9/L | 2026-09-13T04:00:00Z | 2026-09-13T04:45:00Z |

- [ ] agree   - [ ] disagree: ______

## MT-0877 - conflicting_evidence / same_time_disagreement

- patient: P28350  encounter restriction: -  as_of: 2026-03-06T08:00:00Z
- claim: `{"concept": "potassium", "value": "3.1", "unit": "mmol/L"}`
- expected: **CONFLICTING_EVIDENCE** - two records at the same time disagree; the claim matches only one

| record | patient | enc | value | unit | measured | available |
|---|---|---|---|---|---|---|
| lab | P28350 | E627 | 3.1 | mmol/L | 2026-03-06T05:00:00Z | 2026-03-06T05:45:00Z |
| poc | P28350 | E627 | 5.9 | mmol/L | 2026-03-06T05:00:00Z | 2026-03-06T05:45:00Z |

- [ ] agree   - [ ] disagree: ______

## MT-0215 - numeric_error / decimal_shift

- patient: P30059  encounter restriction: -  as_of: 2026-06-20T13:00:00Z
- claim: `{"concept": "magnesium", "value": "33.0", "unit": "mg/dL"}`
- expected: **CONTRADICTED** - latest value is 3.3; claim states 33.0

| record | patient | enc | value | unit | measured | available |
|---|---|---|---|---|---|---|
| r1 | P30059 | E772 | 3.3 | mg/dL | 2026-06-20T04:00:00Z | 2026-06-20T04:45:00Z |

- [ ] agree   - [ ] disagree: ______

## MT-0007 - correct / latest_exact

- patient: P43969  encounter restriction: -  as_of: 2026-06-11T21:00:00Z
- claim: `{"concept": "potassium", "value": "4.9", "unit": "mmol/L"}`
- expected: **SUPPORTED** - claim equals the latest available value

| record | patient | enc | value | unit | measured | available |
|---|---|---|---|---|---|---|
| r1 | P43969 | E446 | 5.8 | mmol/L | 2026-06-11T06:00:00Z | 2026-06-11T06:45:00Z |
| r2 | P43969 | E446 | 3.6 | mmol/L | 2026-06-11T12:00:00Z | 2026-06-11T12:45:00Z |
| r3 | P43969 | E446 | 4.9 | mmol/L | 2026-06-11T18:00:00Z | 2026-06-11T18:45:00Z |

- [ ] agree   - [ ] disagree: ______

## MT-0931 - unsupported_claim / negated_text

- patient: P54230  encounter restriction: -  as_of: 2026-08-05T03:00:00Z
- claim: `{"kind": "text", "text": "Creatinine is not 3.1 mg/dL"}`
- expected: **NOT_VERIFIABLE** - negation

| record | patient | enc | value | unit | measured | available |
|---|---|---|---|---|---|---|
| r1 | P54230 | E449 | 3.1 | mg/dL | 2026-08-05T00:00:00Z | 2026-08-05T00:45:00Z |

- [ ] agree   - [ ] disagree: ______

## MT-0700 - trend_error / stable_with_excursion

- patient: P94373  encounter restriction: -  as_of: 2026-06-24T16:00:00Z
- claim: `{"kind": "trend", "concept": "lactate", "direction": "stable", "threshold": "0.7", "unit": "mmol/L"}`
- expected: **CONTRADICTED** - claimed stable within a threshold but the value swings well beyond it

| record | patient | enc | value | unit | measured | available |
|---|---|---|---|---|---|---|
| r1 | P94373 | E446 | 5.9 | mmol/L | 2026-06-24T01:00:00Z | 2026-06-24T01:45:00Z |
| r2 | P94373 | E446 | 8.3 | mmol/L | 2026-06-24T07:00:00Z | 2026-06-24T07:45:00Z |
| r3 | P94373 | E446 | 5.9 | mmol/L | 2026-06-24T13:00:00Z | 2026-06-24T13:45:00Z |

- [ ] agree   - [ ] disagree: ______

## MT-0945 - unsupported_claim / negated_text

- patient: P19590  encounter restriction: -  as_of: 2026-03-10T07:00:00Z
- claim: `{"kind": "text", "text": "Hemoglobin is not 12.8 g/dL"}`
- expected: **NOT_VERIFIABLE** - negation

| record | patient | enc | value | unit | measured | available |
|---|---|---|---|---|---|---|
| r1 | P19590 | E783 | 12.8 | g/dL | 2026-03-10T04:00:00Z | 2026-03-10T04:45:00Z |

- [ ] agree   - [ ] disagree: ______

## MT-0319 - unit_error / unconverted_number

- patient: P67946  encounter restriction: -  as_of: 2026-03-04T11:00:00Z
- claim: `{"concept": "glucose", "value": "245", "unit": "mmol/L"}`
- expected: **CONTRADICTED** - number in mg/dL written with unit mmol/L without conversion (x0.05551)

| record | patient | enc | value | unit | measured | available |
|---|---|---|---|---|---|---|
| r1 | P67946 | E130 | 245 | mg/dL | 2026-03-04T02:00:00Z | 2026-03-04T02:45:00Z |

- [ ] agree   - [ ] disagree: ______
