# Phase 7 — Validation, Security and Safe Execution Boundaries

## Goal

Strengthen validation and make the safety contract explicit. Scanning and patch validation must not execute repository code. Optional test execution must be clearly separated and opt-in.

## Prompt for Antigravity

Read `00_PROJECT_SPEC.md` and inspect the scanner, patch generator and CLI. Implement only Phase 7. Keep the core product local and CLI-based.

### Validation pipeline

1. Validate generated source using both LibCST parsing and Python AST parsing.
2. Run Ruff checks on changed files when Ruff is available. Use subprocess timeouts and capture output safely. Do not run arbitrary project-defined commands from configuration.
3. Verify patch invariants:
   - only expected files changed;
   - source hashes match before applying;
   - inserted log statement is not duplicated;
   - no business logic or exception behavior changed;
   - no obvious secret/token/password interpolation was added.
4. Return a structured validation report with individual check status: `passed`, `failed`, `skipped` or `not_applicable`.
5. Never claim that syntax/lint success proves runtime correctness.

### Test execution policy

- Do not run repository tests during ordinary scan or patch generation.
- If adding `--run-tests`, make it opt-in and display a warning that repository tests execute untrusted code.
- Require an explicit confirmation.
- Prefer running in a Docker container with no network, resource limits, read-only input mount and a separate writable temporary directory. Do not assume Docker is installed; if safe isolation is unavailable, refuse or skip test execution and explain why.
- Do not install the repository's dependencies automatically.
- Keep test-runner implementation narrowly scoped. It is acceptable for the MVP to provide “test execution not enabled; run tests manually in your isolated environment” rather than building a complex sandbox.

### Secret and privacy checks

1. Add conservative checks for common credential patterns in newly added log statements (API keys, bearer tokens, password-like variable names, session tokens and common secret assignments).
2. Avoid logging request bodies or full object representations by default.
3. Add tests for safe static messages and suspicious f-string/interpolated log messages.
4. Ensure API keys and provider configuration never appear in reports, errors or debug output.
5. Redact obvious secrets in LLM context and test this behavior.

### Repository safety

Re-check path containment before patching. Never write outside the selected repository unless the user explicitly selects an output path. Do not follow symlinks to write targets. Use atomic writes where possible and preserve file permissions.

### Acceptance criteria

- `scan` never executes repository code.
- Patch validation is structured and clearly distinguishes skipped checks from passed checks.
- Applying a patch requires explicit user confirmation and a fresh source check.
- Sensitive-data checks catch the included test cases.
- Optional test execution is not run by default and is not allowed without a safety warning/confirmation.
- `pytest` and `ruff check .` pass.

Stop after Phase 7.
