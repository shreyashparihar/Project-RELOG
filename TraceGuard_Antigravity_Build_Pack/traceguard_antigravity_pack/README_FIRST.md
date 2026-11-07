# TraceGuard — Antigravity Build Pack

This folder contains the project specification and sequential implementation prompts for building **TraceGuard**, a Python-first diagnostic-readiness auditor and safe auto-instrumentation tool.

## How to use these files

1. Create an empty folder/repository named `TraceGuard` and open it in Antigravity.
2. Copy these Markdown files into a `project_docs/` folder in that repository (or keep this pack open and attach the files to Antigravity as context).
3. Start by giving Antigravity `00_PROJECT_SPEC.md` and `01_PHASE_FOUNDATION.md`.
4. Complete one phase at a time. After a phase passes its acceptance criteria, move to the next phase.
5. Do not ask Antigravity to implement every phase in one giant prompt. That makes debugging and review much harder.
6. Keep the project runnable after every phase. Commit working milestones to Git.

## Recommended sequence

| Order | File | Result |
|---|---|---|
| 0 | `00_PROJECT_SPEC.md` | Shared requirements and architectural rules |
| 1 | `01_PHASE_FOUNDATION.md` | Installable Python package and CLI skeleton |
| 2 | `02_PHASE_REPOSITORY_SCANNER.md` | Safe repository discovery and inventory |
| 3 | `03_PHASE_AST_FAILURE_ANALYSIS.md` | AST parsing and first failure-path findings |
| 4 | `04_PHASE_OBSERVABILITY_ANALYSIS.md` | Existing logging, propagation and uncertainty analysis |
| 5 | `05_PHASE_LLM_REASONING.md` | Optional LLM assessment with structured output |
| 6 | `06_PHASE_PATCH_GENERATION.md` | Reviewable, minimal instrumentation patches |
| 7 | `07_PHASE_VALIDATION_AND_SAFETY.md` | Patch validation and safe execution boundaries |
| 8 | `08_PHASE_BENCHMARK_EVALUATION.md` | Labelled benchmark and honest evaluation metrics |
| 9 | `09_PHASE_CLI_REPORTING_AND_DOCS.md` | Polished CLI, reports and project documentation |
| Optional | `optional/10_PHASE_FASTAPI_API.md` | API wrapper around the same core engine |
| Optional | `optional/11_PHASE_WEB_DASHBOARD.md` | Dashboard after the core product is stable |

## Important working rules

- Build the **CLI and Python analysis engine first**. A website is optional and comes later.
- Python is the only supported language in the first version.
- The analyzer must never execute scanned repository code during ordinary scanning.
- LLM usage must be optional. A deterministic scan must work without an API key.
- Do not upload source code to an LLM unless the user explicitly enables the LLM stage.
- Never modify source files during `scan`. Patch generation must produce a diff first. Applying a patch requires a separate, explicit user action.
- Do not claim that TraceGuard detects every possible runtime failure or guarantees complete observability.
- Treat uncertainty honestly. A local absence of logging does not prove that no global handler, agent, trace collector or external telemetry captures the error.
- Do not invent benchmark results. Report only measurements produced by the benchmark suite.

## What a successful strong MVP looks like

A developer can run:

```bash
traceguard scan ./sample_app --no-llm --report ./traceguard-report.json
```

The tool scans Python source files, reports candidate diagnostic gaps with file/line evidence and confidence, and does not modify the repository. With LLM analysis explicitly enabled, it can add contextual assessments. For supported cases, it can generate a minimal patch as a diff, validate the modified source, and ask the developer before applying anything.

## Antigravity prompt style

Each phase file includes a prompt. Paste the entire phase prompt into Antigravity. Ask it to:

1. Inspect the current repository and the project spec.
2. Briefly describe its implementation plan.
3. Implement only the current phase.
4. Run the relevant tests and fix failures.
5. Summarize changed files, commands run, test results, limitations and the exact next phase.

Do not let it skip acceptance criteria just to move forward.
