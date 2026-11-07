# Optional Phase 10 — FastAPI API Wrapper

## When to use this phase

Only start after Phases 1–9 are complete, tests pass, and the CLI works reliably. This phase exposes the existing engine through an API; it must not create a second implementation of the scanner.

## Prompt for Antigravity

Read `00_PROJECT_SPEC.md` and inspect the completed CLI/core engine. Add a thin FastAPI service that calls the same application services used by the CLI. Do not duplicate analyzer logic and do not add a frontend in this phase.

### Requirements

1. Add FastAPI and Uvicorn as optional API dependencies or a documented extra.
2. Provide endpoints such as:
   - `GET /health`;
   - `POST /scans` to start a scan against an explicitly configured, server-accessible repository path;
   - `GET /scans/{scan_id}` to retrieve status/results;
   - `GET /scans/{scan_id}/findings` to list findings;
   - `POST /scans/{scan_id}/patches/{finding_id}` to generate a dry-run diff.
3. Do not accept arbitrary server filesystem paths from unauthenticated callers. Restrict scans to a configured workspace root and validate path containment.
4. Do not expose an endpoint that automatically applies a patch in the first API version.
5. Do not expose arbitrary shell commands or arbitrary test execution.
6. Add request/response Pydantic schemas and API tests.
7. Keep LLM use opt-in and disclose that relevant code snippets may be transmitted to the configured provider.
8. Add request size limits, timeouts and basic rate limiting or document why deployment must provide it.
9. Avoid storing source code or scan reports longer than necessary; document retention behavior.
10. Do not add user accounts or OAuth unless required by a real deployment target.

### Acceptance criteria

- API calls use the same core services as the CLI.
- Workspace path restrictions are tested.
- No arbitrary patch application or shell execution is exposed.
- API tests pass and the service starts using documented commands.

Stop after this optional phase.
