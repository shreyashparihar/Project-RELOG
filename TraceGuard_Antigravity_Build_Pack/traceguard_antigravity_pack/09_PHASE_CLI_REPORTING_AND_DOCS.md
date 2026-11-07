# Phase 9 — CLI Polish, Reports and Portfolio Documentation

## Goal

Polish the developer experience and prepare a clear, reproducible GitHub portfolio project. Do not add a mandatory web dashboard.

## Prompt for Antigravity

Read `00_PROJECT_SPEC.md` and inspect all implemented phases. This is the final core-MVP phase. Improve the CLI and documentation without introducing unrelated features or changing the core analysis semantics.

### CLI requirements

Provide predictable help and examples for:

```bash
traceguard --help
traceguard scan ./examples/sample_fastapi_app --no-llm --report ./artifacts/report.json
traceguard scan ./examples/sample_fastapi_app --llm --report ./artifacts/report.json
traceguard show ./artifacts/report.json
traceguard patch ./examples/sample_fastapi_app --finding TG-001 --dry-run
traceguard patch ./examples/sample_fastapi_app --finding TG-001 --apply
```

Adapt names to the existing implementation if needed, but document the final commands accurately.

- Use Rich tables/panels for concise terminal summaries.
- Provide `--format text|json` where useful.
- Display severity, status, file/line, category and finding ID.
- Do not flood the terminal with entire source snippets.
- Provide a detailed `show` command for an individual report/finding if feasible.
- Keep exit codes documented and sensible.
- Make sure `--help` is current.

### Reports

- JSON report should be stable, versioned and suitable for tooling.
- Markdown report should include summary, findings, evidence, recommendations, validation and limitations.
- Never include provider API keys or raw secrets.
- Label LLM findings and static findings separately.

### Example application

Create a small FastAPI example repository with a few intentionally varied cases:
- one clearly swallowed exception;
- one correctly logged and re-raised exception;
- one uncertain propagated exception;
- one external API/database boundary.

Include tests and explain that the app is a deliberately small demonstration fixture, not a production application. Do not include real credentials or external service dependencies.

### README requirements

Write a polished README containing:

1. Problem statement and intended users.
2. What TraceGuard does and does not do.
3. Architecture diagram (Mermaid is acceptable).
4. Installation instructions.
5. CLI quick start.
6. Example findings and generated diff.
7. LLM configuration and privacy disclosure.
8. Safety model and human approval workflow.
9. Benchmark methodology and actual measured results only.
10. Known limitations and future work.
11. Screenshots/GIF placeholders only if real assets exist; do not claim screenshots are included when they are not.

### Demo material

Create `docs/DEMO_SCRIPT.md` with a 2–3 minute walkthrough:
- show the example repository;
- run a static scan;
- inspect a finding;
- show an already-instrumented handler that was not flagged;
- optionally run the LLM stage;
- generate a diff;
- validate it;
- explain limitations and measured performance.

### Final quality checks

Run all unit tests and Ruff. Verify installation from a clean environment if practical. Run the exact README commands against the included example application. Fix broken commands and stale claims.

### Acceptance criteria

- A new developer can install and run the project by following the README.
- The demo works without an LLM API key.
- The optional LLM setup is documented and clearly opt-in.
- Findings and patches are reviewable.
- Actual benchmark outputs are shown accurately.
- Limitations are clear and no unsupported claims are made.

At completion, provide a concise project handoff: architecture, commands, tests, benchmark results, limitations and possible next enhancements. Do not start optional web/API phases automatically.
