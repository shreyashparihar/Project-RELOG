# Phase 6 — Safe Patch Generation with LibCST

## Goal

Generate minimal, reviewable instrumentation patches for a narrow set of high-confidence findings. The first patch type should add a safe exception log to a supported exception handler that suppresses an exception.

## Prompt for Antigravity

Read `00_PROJECT_SPEC.md` and inspect the finding schema, detectors and observability analyzer. Implement only Phase 6. Do not add a web UI. Do not automatically modify source files during scans.

### Requirements

1. Add LibCST as a dependency for source-preserving Python transformations.
2. Create a patch-planning layer that receives a finding ID and its evidence. Do not let the LLM directly write arbitrary files.
3. Implement one narrow automatic transformation first:
   - target a supported `except` handler;
   - handler suppresses a known exception with a fallback return or pass;
   - no recognized log exists in the handler;
   - a safe logger is already available, or can be introduced with a conservative, tested module-level pattern;
   - do not alter the return value, exception type, transaction behavior or control flow.
4. Prefer `logger.exception("operation.failed")` or a similarly stable, useful event message when it is valid for the exception handler. Do not interpolate arbitrary objects or sensitive values.
5. If introducing a module logger, use the standard library pattern only when it does not collide with existing names/imports:

   ```python
   import logging
   logger = logging.getLogger(__name__)
   ```

   Do not configure global logging handlers or levels inside a library/application module.
6. Use LibCST to preserve formatting and comments. Do not use regex-based source rewriting.
7. Produce a unified diff and patch metadata. The default behavior is dry-run only.
8. Add a command such as:

   ```bash
   traceguard patch ./repo --finding TG-001 --dry-run
   ```

9. Applying changes must require an explicit `--apply` flag and an interactive confirmation (or a separate explicit non-interactive confirmation option). Never apply patches as part of `scan`.
10. Before applying, verify that the target file has not changed since the patch was created. Use a source hash or regenerate the patch against current content. Refuse on conflict.
11. If a finding is `needs_review`, `informational` or unsupported, do not generate an automatic patch. Return a manual recommendation explaining why.
12. Keep the original file content available for comparison and ensure only the intended file/handler is changed.

### Patch validation before display/application

- Reparse modified source with `ast.parse` and LibCST.
- Verify that the original target handler still exists.
- Verify that a logger statement was inserted exactly once.
- Verify that return/raise statements and surrounding statements remain unchanged apart from the instrumentation insertion and any required logger declaration/import.
- Generate a unified diff for human review.

### Tests

Include tests for:
- existing logger: no patch generated;
- swallowed exception with existing logger variable: patch generated;
- swallowed exception with no logger: safe module logger added only when unambiguous;
- name collision: refuse automatic patch;
- unsupported handler: manual recommendation only;
- source hash changed: refuse applying stale patch;
- comments and formatting preserved;
- repeated patch generation does not create duplicate logs.

### Acceptance criteria

- Scan remains read-only.
- Patch command defaults to a diff and never silently applies changes.
- Only the supported pattern is automatically transformed.
- Generated source parses and passes patch-specific tests.
- Unsupported or ambiguous cases receive manual recommendations, not risky code edits.
- `pytest` and `ruff check .` pass.

Stop after Phase 6.
