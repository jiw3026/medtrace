# MedTrace-Bench v0.1 results - medtrace 0.1.0

| metric | value |
|---|---|
| verifier | medtrace 0.1.0 |
| dataset | medtrace_bench_v0.1.jsonl |
| cases | 1000 |
| accuracy | 1.0 |
| macro_f1 | 1.0 |
| false_support_rate | 0.0 |
| false_support_count | 0 |
| error_detection_recall | 1.0 |
| injected_error_non_support_rate | 1.0 |
| verification_coverage | 1.0 |
| time_total_s | 1.103 |
| time_per_case_ms | 1.103 |
| peak_python_alloc_mb | 0.87 |

| class | precision | recall | F1 | support |
|---|---|---|---|---|
| SUPPORTED | 1.0 | 1.0 | 1.0 | 200 |
| CONTRADICTED | 1.0 | 1.0 | 1.0 | 500 |
| INSUFFICIENT_EVIDENCE | 1.0 | 1.0 | 1.0 | 100 |
| CONFLICTING_EVIDENCE | 1.0 | 1.0 | 1.0 | 100 |
| NOT_VERIFIABLE | 1.0 | 1.0 | 1.0 | 100 |

Confusion matrix (rows = expected, columns = predicted):

| expected \ predicted | SUPPORTED | CONTRADICTED | INSUFFICIENT_EVIDENCE | CONFLICTING_EVIDENCE | NOT_VERIFIABLE |
|---|---|---|---|---|---|
| SUPPORTED | 200 | 0 | 0 | 0 | 0 |
| CONTRADICTED | 0 | 500 | 0 | 0 | 0 |
| INSUFFICIENT_EVIDENCE | 0 | 0 | 100 | 0 | 0 |
| CONFLICTING_EVIDENCE | 0 | 0 | 0 | 100 | 0 |
| NOT_VERIFIABLE | 0 | 0 | 0 | 0 | 100 |

| category/subcategory | accuracy |
|---|---|
| conflicting_evidence/same_time_disagreement | 1.0 |
| correct/comparator | 1.0 |
| correct/latest_converted | 1.0 |
| correct/latest_exact | 1.0 |
| correct/observed_at_exact | 1.0 |
| correct/rounded | 1.0 |
| correct/trend | 1.0 |
| identity_error/claim_names_other_patient | 1.0 |
| identity_error/value_from_previous_admission | 1.0 |
| insufficient_evidence/no_record_of_test | 1.0 |
| insufficient_evidence/right_value_wrong_time | 1.0 |
| insufficient_evidence/single_point_trend | 1.0 |
| insufficient_evidence/value_only_in_other_patient | 1.0 |
| numeric_error/decimal_shift | 1.0 |
| numeric_error/perturbed | 1.0 |
| temporal_error/claim_after_as_of | 1.0 |
| temporal_error/outdated_value | 1.0 |
| temporal_error/result_not_yet_available | 1.0 |
| trend_error/stable_with_excursion | 1.0 |
| trend_error/wrong_direction | 1.0 |
| unit_error/unconverted_number | 1.0 |
| unsupported_claim/hedged_text | 1.0 |
| unsupported_claim/missing_unit | 1.0 |
| unsupported_claim/negated_text | 1.0 |
| unsupported_claim/unsupported_unit | 1.0 |

Mismatches: 0 (see mismatches.json)
