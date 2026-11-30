# Relog Benchmark Evaluation Report (v1.0.0)

- **Relog Version:** 0.1.0
- **Evaluated Timestamp:** 2026-11-07T20:18:54.356548+00:00
- **Total Scenarios Evaluated:** 40
- **LLM Stage Baseline:** not_run

## 1. Confirmed Gap Detection Performance (Binary Metrics)

| Metric | Value |
| :--- | :--- |
| **True Positives (TP)** | 15 |
| **False Positives (FP)** | 0 |
| **True Negatives (TN)** | 25 |
| **False Negatives (FN)** | 0 |
| **Precision** | **100.0%** (1.0) |
| **Recall** | **100.0%** (1.0) |
| **F1-Score** | **100.0%** (1.0) |

## 2. Automated Patch Generation & Invariant Metrics

| Metric | Value |
| :--- | :--- |
| **Supported Fixtures Eligible** | 15 |
| **Patches Generated** | 15 |
| **Syntax Validated (LibCST & AST)** | 15 |
| **Safety Invariants Passed** | 15 |
| **Patch Success Rate** | **100.0%** |

## 3. Detailed Scenario Results

| ID | Scenario File | Expected | Predicted | Match | Patch Invariants |
| :--- | :--- | :--- | :--- | :---: | :---: |
| `BM-001` | `bm_001_swallowed_pass.py` | `confirmed_local_gap` | `confirmed_local_gap` | PASS | PASS |
| `BM-002` | `bm_002_swallowed_return_none.py` | `confirmed_local_gap` | `confirmed_local_gap` | PASS | PASS |
| `BM-003` | `bm_003_swallowed_return_false.py` | `confirmed_local_gap` | `confirmed_local_gap` | PASS | PASS |
| `BM-004` | `bm_004_swallowed_fallback_zero.py` | `confirmed_local_gap` | `confirmed_local_gap` | PASS | PASS |
| `BM-005` | `bm_005_swallowed_fallback_list.py` | `confirmed_local_gap` | `confirmed_local_gap` | PASS | PASS |
| `BM-006` | `bm_006_logger_exception.py` | `already_instrumented` | `already_instrumented` | PASS | N/A |
| `BM-007` | `bm_007_logging_exception.py` | `already_instrumented` | `already_instrumented` | PASS | N/A |
| `BM-008` | `bm_008_logger_error_exc_info.py` | `already_instrumented` | `already_instrumented` | PASS | N/A |
| `BM-009` | `bm_009_logged_and_reraised.py` | `already_instrumented` | `already_instrumented` | PASS | N/A |
| `BM-010` | `bm_010_reraised_without_log.py` | `needs_review` | `needs_review` | PASS | N/A |
| `BM-011` | `bm_011_global_handler_app_exception.py` | `already_instrumented` | `none` | FAIL | N/A |
| `BM-012` | `bm_012_vague_log_error.py` | `needs_review` | `needs_review` | PASS | N/A |
| `BM-013` | `bm_013_vague_log_failed.py` | `needs_review` | `needs_review` | PASS | N/A |
| `BM-014` | `bm_014_http_call_with_local_handler.py` | `informational` | `informational` | PASS | N/A |
| `BM-015` | `bm_015_http_call_propagating.py` | `informational` | `informational` | PASS | N/A |
| `BM-016` | `bm_016_db_commit_failure.py` | `informational` | `informational` | PASS | N/A |
| `BM-017` | `bm_017_db_query_propagating.py` | `informational` | `none` | FAIL | N/A |
| `BM-018` | `bm_018_background_task_swallowed.py` | `confirmed_local_gap` | `confirmed_local_gap` | PASS | PASS |
| `BM-019` | `bm_019_background_task_logged.py` | `already_instrumented` | `already_instrumented` | PASS | N/A |
| `BM-020` | `bm_020_simple_function_no_boundary.py` | `none` | `none` | PASS | N/A |
| `BM-021` | `bm_021_simple_string_formatter.py` | `none` | `none` | PASS | N/A |
| `BM-022` | `bm_022_sensitive_log_password.py` | `needs_review` | `already_instrumented` | FAIL | N/A |
| `BM-023` | `bm_023_sensitive_log_token.py` | `needs_review` | `needs_review` | PASS | N/A |
| `BM-024` | `bm_024_caller_catches_callee.py` | `already_instrumented` | `already_instrumented` | PASS | N/A |
| `BM-025` | `bm_025_swallowed_os_error_pass.py` | `confirmed_local_gap` | `confirmed_local_gap` | PASS | PASS |
| `BM-026` | `bm_026_swallowed_json_decode.py` | `confirmed_local_gap` | `confirmed_local_gap` | PASS | PASS |
| `BM-027` | `bm_027_swallowed_key_error.py` | `confirmed_local_gap` | `confirmed_local_gap` | PASS | PASS |
| `BM-028` | `bm_028_swallowed_file_not_found.py` | `confirmed_local_gap` | `confirmed_local_gap` | PASS | PASS |
| `BM-029` | `bm_029_logging_info_vague.py` | `needs_review` | `needs_review` | PASS | N/A |
| `BM-030` | `bm_030_custom_exception_swallowed.py` | `confirmed_local_gap` | `confirmed_local_gap` | PASS | PASS |
| `BM-031` | `bm_031_multiple_handlers_one_swallowed.py` | `confirmed_local_gap` | `confirmed_local_gap` | PASS | PASS |
| `BM-032` | `bm_032_multiple_handlers_all_logged.py` | `already_instrumented` | `already_instrumented` | PASS | N/A |
| `BM-033` | `bm_033_chained_exception_raise.py` | `already_instrumented` | `none` | FAIL | N/A |
| `BM-034` | `bm_034_async_swallowed_exception.py` | `confirmed_local_gap` | `confirmed_local_gap` | PASS | PASS |
| `BM-035` | `bm_035_async_logged_exception.py` | `already_instrumented` | `already_instrumented` | PASS | N/A |
| `BM-036` | `bm_036_http_delete_boundary.py` | `informational` | `informational` | PASS | N/A |
| `BM-037` | `bm_037_database_rollback_unlogged.py` | `confirmed_local_gap` | `confirmed_local_gap` | PASS | PASS |
| `BM-038` | `bm_038_nested_try_blocks.py` | `confirmed_local_gap` | `confirmed_local_gap` | PASS | PASS |
| `BM-039` | `bm_039_clean_class_methods.py` | `none` | `none` | PASS | N/A |
| `BM-040` | `bm_040_sensitive_request_body_log.py` | `needs_review` | `needs_review` | PASS | N/A |

## 4. Methodological Limitations

- Detection metrics evaluate static AST and local error-propagation heuristics.
- A failure to detect a gap does not imply production safety; global frameworks require separate review.
- Patch metrics evaluate syntax and structural invariants, not runtime semantic correctness.
