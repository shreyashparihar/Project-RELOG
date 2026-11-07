# Phase 4 — Existing Observability and Error-Propagation Analysis

## Goal

Reduce false positives by checking whether diagnostic information already exists. This phase adds conservative recognition of logger calls, handler behavior and a limited set of error-propagation patterns.

## Prompt for Antigravity

Read `00_PROJECT_SPEC.md` and inspect the current implementation. Implement only Phase 4. Do not use an LLM and do not generate patches yet.

### Requirements

1. Create an observability analysis module separate from the failure detectors.
2. Recognize common standard-library logging patterns:
   - `logger.exception(...)`;
   - `logger.error(...)`;
   - `logger.warning(...)`;
   - `logging.exception(...)`;
   - logger variables created through common `logging.getLogger(...)` assignments.
3. Distinguish a log call from a string that merely contains the word `logger`.
4. Inspect the body of each exception handler for logging, `raise`, return/fallback behavior and re-throw behavior.
5. Recognize basic module-level exception-handler patterns and common FastAPI `@app.exception_handler(...)` decorators where feasible. Treat discovery as partial; do not assume all framework middleware or third-party integrations have been found.
6. Add limited same-file propagation analysis where a function calls another locally defined function and the call is enclosed in a recognized try/except. Do not attempt full interprocedural analysis.
7. Reclassify findings using the project statuses:
   - `confirmed_local_gap` only for strong local evidence of a swallowed exception with no recognized local logging;
   - `already_instrumented` when a meaningful local handler is identified;
   - `needs_review` when global handling or cross-function capture is uncertain;
   - `informational` for boundaries where no defect can be concluded.
8. Explain the difference between “no logger found in this handler” and “no telemetry exists anywhere.” Never make the latter claim from local AST evidence alone.
9. Add evidence explaining what patterns were inspected and what was not observable.
10. Add tests proving that a function with `logger.exception` is not flagged as a missing log, a swallowed exception is flagged, a re-raised exception without local logging is uncertain, and a recognizable application-level handler changes the classification only where the relationship can be justified.

### Avoid overreach

- Do not infer runtime behavior from variable names alone.
- Do not claim a global handler catches a specific exception unless the static relationship is recognizable.
- Do not mark all HTTP/database calls as logging gaps.
- Do not equate a log's existence with log quality. A vague log can be `needs_review`, not automatically “fixed.”

### Acceptance criteria

- Existing local logging is recognized.
- Suppressed exceptions and propagated exceptions are distinguished.
- Uncertain global/cross-file behavior is reported honestly.
- Tests cover false-positive-sensitive examples.
- `traceguard scan PATH --no-llm` produces a more useful report with statuses and evidence.
- `pytest` and `ruff check .` pass.

Stop after Phase 4.
