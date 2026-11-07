# Phase 3 — AST Parsing and Deterministic Failure Analysis

## Goal

Parse discovered Python files and implement the first deterministic detectors. The main target is exception handlers that suppress failures without recognizable logging or propagation. Also identify selected database and external HTTP boundaries conservatively.

## Prompt for Antigravity

Read `00_PROJECT_SPEC.md`, then inspect the existing scanner, data models and tests. Implement only Phase 3. Do not add LLM calls or code modifications yet.

### Part A — AST parser

1. Parse each discovered `.py` file using Python's built-in `ast` module.
2. Never import or execute the target source file.
3. On `SyntaxError`, record the path, line/column and parser message; continue scanning other files.
4. Extract functions, async functions, classes, calls, `try` statements, exception handlers, return/raise statements and source line ranges.
5. Keep source snippets bounded and use them only as local analysis context. Do not put full source files into the report.
6. Use AST node relationships rather than regex-only source searches for control structure.

### Part B — Initial detectors

Implement a small detector framework with typed inputs/outputs. Include:

**Detector 1: suppressed exception handler**

Flag a candidate when a handler catches an exception and its body appears to suppress it, for example:
- `pass`;
- `return None`, `return False`, or another obvious fallback literal;
- assignment of a fallback followed by normal exit;
- no recognizable logging call and no re-raise in that handler.

Do not treat every `return` as a defect. Use evidence and keep uncertain cases at `needs_review`.

**Detector 2: vague exception logging**

Identify a handler that logs only a generic message without traceback or useful operation context, where the pattern can be recognized reliably. Do not call it a confirmed gap; mark it as `needs_review` and explain why it may be inadequate.

**Detector 3: failure boundaries**

Identify selected calls such as `requests.get/post/...`, `httpx.get/post/...`, recognizable SQLAlchemy session operations such as `commit`/`flush`, and common database execute calls. Report them as boundaries or candidates. Do not claim that a missing local log means the failure is unobserved; exceptions may propagate to outer middleware or global handlers.

### Part C — Findings

1. Implement the `Finding` data model from the project spec if not already present.
2. Every finding must include repository-relative file path, line number, function name when available, category, status, severity, evidence, explanation, recommendation and limitations.
3. Use stable IDs within a report, such as `TG-001`.
4. Deduplicate repeated findings for the same source location and category.
5. Keep detector output deterministic: the same source and configuration should produce the same static findings.

### Required example fixtures

Create a small fixture module with at least:
- an exception swallowed with `return None` and no log;
- an exception swallowed with `pass`;
- an exception logged with `logger.exception` and re-raised;
- an exception logged with `logging.exception`;
- an exception re-raised without local logging;
- a handler with a vague message;
- an external HTTP call;
- a database commit;
- a syntax-invalid Python file.

Add positive and negative tests for each detector. The correctly logged and re-raised cases must not be flagged as missing local logging. The re-raised-without-log case should normally be marked informational or `needs_review`, not a confirmed gap.

### CLI behavior

`traceguard scan PATH --no-llm` should now display deterministic findings. Keep JSON report output stable and machine-readable.

### Acceptance criteria

- AST parsing works without executing repository code.
- Syntax errors are isolated and reported.
- Each initial detector has unit tests.
- Findings include precise source evidence.
- Uncertain external boundaries are not falsely labelled as confirmed logging defects.
- Re-scanning the same fixture produces equivalent static results.
- `pytest` and `ruff check .` pass.

Stop after Phase 3.
