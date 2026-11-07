# Optional Phase 11 — Web Dashboard

## When to use this phase

Only start after the CLI and optional API are stable. The dashboard is a presentation layer; it must not contain duplicate scanning or patch-generation logic.

## Prompt for Antigravity

Read `00_PROJECT_SPEC.md` and inspect the completed FastAPI API. Build a clean, accessible dashboard for reviewing TraceGuard reports. Keep the UI focused on developer workflows rather than decorative charts.

### Suggested stack

- Next.js with TypeScript.
- A small component system and accessible UI primitives.
- API calls to the existing TraceGuard FastAPI service.

### Screens

1. **Repository/scan page:** select an allowed repository workspace and start a scan.
2. **Scan summary:** files scanned, parse failures, finding counts by status/severity, LLM status and limitations.
3. **Findings list:** filter by severity, status, category and file.
4. **Finding detail:** source location, evidence, explanation, uncertainty, recommendation and safe-context notes.
5. **Patch review:** unified diff, validation checks and explicit approval state. In this phase, keep patch application disabled unless a secure, authenticated workflow is designed and reviewed.

### UX requirements

- Show `confirmed_local_gap`, `needs_review`, `informational` and `already_instrumented` distinctly.
- Never present a heuristic candidate as a confirmed production incident.
- Display when LLM analysis was not requested or unavailable.
- Make limitations visible rather than hiding them in a footer.
- Provide useful loading, empty, error and partial-result states.
- Keep typography, spacing and code readability suitable for a developer tool.
- Do not invent scan statistics or demo results.

### Security requirements

- Do not expose arbitrary local paths.
- Do not render source code as executable HTML.
- Escape code and report content.
- Do not store provider API keys in browser storage.
- Do not add a client-side route that bypasses backend workspace validation.

### Acceptance criteria

- Dashboard uses the existing API only.
- Findings can be filtered and inspected.
- Diff display is readable and safely escaped.
- API errors and partial results are shown honestly.
- No unsupported auto-apply behavior is introduced.

Stop after this optional phase.
