# Relog

**Relog** is a Python-first diagnostic-readiness auditor and safe auto-instrumentation tool.

> *If this operation fails, will the available telemetry give us enough information to understand what happened?*

Relog inspects Python source repositories, identifies code paths where failures may be swallowed or difficult to diagnose, and proposes safe, reviewable logging improvements.

---

## Current Status: Phase 1 — Foundation & CLI Skeleton

Relog is being implemented phase-by-phase according to the architectural specification.

- [x] **Phase 1: Project Foundation & CLI Skeleton** (Active)
- [ ] Phase 2: Safe Repository Scanner & Inventory
- [ ] Phase 3: AST Parsing & Deterministic Failure Analysis
- [ ] Phase 4: Observability & Error-Propagation Analysis
- [ ] Phase 5: Optional LLM Diagnostic Reasoning
- [ ] Phase 6: Safe Patch Generation with LibCST
- [ ] Phase 7: Validation, Security & Safe Execution Boundaries
- [ ] Phase 8: Labelled Benchmark Evaluation
- [ ] Phase 9: CLI Polish, Reports & Documentation
- [ ] Optional Phase 10: FastAPI API Wrapper
- [ ] Optional Phase 11: Web Dashboard

---

## Installation

### Prerequisites

- Python 3.11 or newer

### Setup

1. Create and activate a virtual environment:

```bash
python -m venv .venv
# On Windows:
.venv\Scripts\activate
# On Linux/macOS:
source .venv/bin/activate
```

2. Install Relog in editable mode with development dependencies:

```bash
python -m pip install -e ".[dev]"
```

---

## Quick Start (CLI Skeleton)

```bash
# View available commands
relog --help

# View version
relog --version

# Scan placeholder (path validation only in Phase 1)
relog scan ./path/to/project
```

---

## Development & Testing

Run the test suite:

```bash
pytest
```

Run code formatting and linting:

```bash
ruff check .
```

---

## Architectural Principles

1. **Read-only by default**: Scans never execute repository code or modify source files.
2. **Deterministic-first**: Static AST analysis works without any API keys or internet connection.
3. **Honest uncertainty**: A missing local log is never conflated with an absence of global telemetry.
4. **Human-in-the-loop**: Automated patches are presented as diffs and require explicit human confirmation.

