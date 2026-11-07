# Phase 1 — Project Foundation and CLI Skeleton

## Goal

Create a clean, installable Python package for TraceGuard. Do not implement repository scanning or AI analysis yet. The result should be a working CLI skeleton with tests and a maintainable package structure.

## Prompt for Antigravity

You are implementing Phase 1 of TraceGuard. First read `00_PROJECT_SPEC.md` completely and follow it as the source of truth. Inspect the current repository before changing anything. Implement only this phase; do not jump ahead to AST detectors, LLM calls, patch generation or a web UI.

### Requirements

1. Use Python 3.11 or newer.
2. Use a `src/` package layout with package name `traceguard`.
3. Create `pyproject.toml` with a development-installable package and a console script named `traceguard`.
4. Use Typer for the CLI and Rich for readable terminal output. Keep CLI functions thin; business logic belongs in separate modules.
5. Use Pydantic v2 for initial shared models/configuration where useful.
6. Create the architectural folders specified in `00_PROJECT_SPEC.md`, but only add files needed for the current phase. Avoid empty placeholder files unless they provide a clear purpose.
7. Create a `traceguard --help` command and a placeholder `traceguard scan` command that validates the path argument and reports that scanning is not implemented yet.
8. Add a version constant and a simple configuration model. Do not read or print secrets.
9. Add a basic test setup with pytest and a test that imports the package and exercises CLI help.
10. Configure Ruff for linting and formatting. Add `.gitignore` entries for virtual environments, caches, build outputs, `.env` and generated scan reports.
11. Add a concise developer-facing README with setup instructions and the current development status.

### Suggested dependencies

Runtime: `typer`, `rich`, `pydantic`, `pydantic-settings`.  
Development: `pytest`, `ruff`, `mypy` (mypy may be configured without requiring every module to be fully typed in this phase).

Do not add an LLM SDK, web framework, database or GitHub SDK in this phase.

### Expected structure

```text
TraceGuard/
  src/traceguard/
    __init__.py
    cli.py
    config.py
    models.py
  tests/
    test_cli.py
  pyproject.toml
  README.md
  .gitignore
```

You may add small files required for a proper package, but keep the structure lean.

### Acceptance criteria

- `python -m pip install -e ".[dev]"` succeeds in a clean virtual environment.
- `traceguard --help` works.
- `traceguard scan --help` works.
- `pytest` passes.
- `ruff check .` passes.
- No scanning, LLM, patching or web functionality is falsely presented as implemented.

### Completion response

After implementation, summarize:
- files created/changed;
- exact install and test commands run;
- test/lint results;
- any deviation from the spec;
- confirmation that Phase 1 acceptance criteria are met or what remains.

Stop after Phase 1. Do not start Phase 2 unless explicitly asked.
