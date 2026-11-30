# Relog

**Relog** is a Python-first diagnostic-readiness auditor and safe auto-instrumentation tool.

> *"If this operation fails, will the available telemetry give us enough information to understand what happened?"*

Relog statically inspects Python codebases to identify swallowed exceptions, unlogged error boundaries, and telemetry gaps. For confirmed gaps, it generates safe, reviewable logging patches that preserve AST control-flow invariants and pass automated security and linter validations.

---

## Project Implementation Status

- [x] **Phase 1: Project Foundation & CLI Skeleton** (Complete)
- [x] **Phase 2: Safe Repository Scanner & Inventory** (Complete)
- [x] **Phase 3: AST Parsing & Deterministic Failure Analysis** (Complete)
- [x] **Phase 4: Observability & Error-Propagation Analysis** (Complete)
- [x] **Phase 5: Optional LLM Diagnostic Reasoning** (Complete)
- [x] **Phase 6: Safe Patch Generation with LibCST** (Complete)
- [x] **Phase 7: Validation, Security & Safe Execution Boundaries** (Complete)
- [x] **Phase 8: Labelled Benchmark Evaluation** (Complete)
- [x] **Phase 9: CLI Polish, Reports & Portfolio Documentation** (Complete)
- [x] **Phase 10: FastAPI REST API Service** (Complete)
- [x] **Phase 11: Interactive Web Dashboard** (Complete)

---

## 1. Problem Statement & Intended Users

Modern distributed systems and backend APIs frequently suffer from silent diagnostic failures:
- Exceptions are caught and suppressed (`except ValueError: pass`) to keep an endpoint from crashing, concealing the root cause of backend bugs.
- Failures are re-raised without contextual parameters or traceback logging, leaving on-call engineers with blind stack traces.
- External database and HTTP calls fail without local telemetry, leaving teams guessing whether failures occurred in the network layer or the application logic.

**Intended Users:**
- **Backend Engineers:** Auditing FastAPI, Flask, Django, or microservice codebases before deploying to production.
- **Platform & Reliability Teams:** Automating diagnostic-readiness gating in CI/CD pipelines to ensure telemetry standards across services.
- **Open Source Maintainers:** Guaranteeing consistent, safe exception logging across contributors.

---

## 2. What Relog Does and Does Not Do

### What Relog Does:
- **Static AST Inspection:** Scans Python repositories without executing untrusted application code.
- **Deterministic Detection:** Discovers swallowed exceptions, unlogged re-raises, and external service boundaries.
- **Error Observability Analysis:** Distinguishes between unhandled gaps, already-instrumented handlers, and uncertain propagation paths.
- **Optional Hybrid LLM Reasoning:** Bounded, secret-redacted source snippets can be evaluated via OpenAI-compatible LLMs to triage edge cases.
- **Safe Patch Generation:** Generates unified diffs using LibCST that preserve existing comments, formatting, and control-flow invariants.
- **Multi-Layer Validation:** Verifies path containment, AST invariants, credential absence, and Ruff linting before proposing changes.
- **Rigorous Evaluation:** Measures detection accuracy and patch safety against a labelled 40-scenario benchmark suite.

### What Relog Does NOT Do:
- **Not a Runtime APM:** Relog does not replace distributed tracing (OpenTelemetry), log aggregators (Datadog, Loki), or runtime error trackers (Sentry).
- **Not Whole-Program Analysis:** Relog does not perform dynamic runtime profiling or full interprocedural taint analysis across third-party framework internals.
- **Never Executes Repository Code Unsafely:** Standard audits and patch generation never execute target code. Optional test execution is restricted to isolated Docker containers.
- **Never Modifies Code Without Confirmation:** Scans are 100% read-only. Patches default to dry-run diffs and require explicit human approval.

---

## 3. Architecture

Relog follows a layered, deterministic-first pipeline:

```mermaid
flowchart TD
    A["Target Repository"] --> B["Scanner & Inventory\n(Path containment, .gitignore, size limits)"]
    B --> C["AST Parser\n(ast.parse, syntax isolation)"]
    C --> D["Deterministic Detectors\n(Swallowed, vague, reraise, boundaries)"]
    D --> E["Observability Analyzer\n(Logger bindings, local propagation)"]
    E --> F{"Candidate Findings"}
    
    F -->|Optional --llm| G["LLM Diagnostic Reasoner\n(Bounded context, secret redaction, schema validation)"]
    F -->|Static Scan --no-llm| H["Audit Findings\n(confirmed_local_gap, needs_review, informational, already_instrumented)"]
    G --> H
    
    H --> I["Reports\n(Console Rich Table, JSON, Markdown)"]
    H --> J["Patch Planner & LibCST\n(Target handler instrumentation)"]
    
    J --> K["Safety & Invariant Validator\n(AST invariance, secret inspection, Ruff lint)"]
    K --> L["Human Approval Gate\n(Unified diff preview --dry-run / explicit --apply)"]
```

---

## 4. Installation

### Prerequisites
- Python 3.11, 3.12, or 3.13
- Optional: Docker (only required if opting into isolated post-patch test suite execution)

### Setup

```bash
# Clone repository
git clone https://github.com/your-org/relog.git
cd relog

# Create virtual environment
python -m venv .venv

# Activate virtual environment
# On Linux/macOS:
source .venv/bin/activate
# On Windows (PowerShell):
.\.venv\Scripts\Activate.ps1

# Install in editable mode
pip install -e .

# Or install with development dependencies (pytest, ruff, mypy):
pip install -e ".[dev]"
```

> [!NOTE]
> **Windows Note:** Windows includes a native system command named `relog.exe` in `System32` (used for performance counter logs). When running on Windows, invoke Relog with `python -m relog` or ensure your virtual environment's `Scripts/` folder takes precedence in your `PATH`.

---

## 5. CLI Quick Start

Relog provides a predictable CLI with comprehensive `--help` on every command:

```bash
# Display CLI commands and options
python -m relog --help

# 1. Deterministic scan on a repository (saves JSON and Markdown reports)
python -m relog scan ./examples/sample_fastapi_app --no-llm --report ./artifacts/report.json --report-md ./artifacts/report.md

# 2. Inspect a saved report summary
python -m relog show ./artifacts/report.json

# 3. Inspect a specific finding with evidence and limitations
python -m relog show ./artifacts/report.json --finding RL-001

# 4. Preview a safe instrumentation patch (dry-run mode)
python -m relog patch ./examples/sample_fastapi_app --finding RL-001 --dry-run

# 5. Apply the patch with human confirmation
python -m relog patch ./examples/sample_fastapi_app --finding RL-001 --apply

# 6. Run the labelled benchmark suite
python -m relog benchmark

# 7. Start the FastAPI REST API server
python -m relog serve --port 8000
```

---

## 6. REST API Service

Relog includes a lightweight FastAPI service that exposes the core auditing engine over HTTP without duplicating scanner logic:

### Endpoints

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/health` | Check API status, version, and active workspace root. |
| `POST` | `/scans` | Initiate a static scan against a repository in the workspace. |
| `GET` | `/scans/{scan_id}` | Retrieve full audit report and diagnostic findings. |
| `GET` | `/scans/{scan_id}/findings` | Query findings with optional `?status=`, `?severity=`, `?category=` filters. |
| `POST` | `/scans/{scan_id}/patches/{finding_id}` | Generate a dry-run LibCST patch proposal with validation status. |

### API Security & Workspace Containment
- **Path Containment:** Requests cannot specify arbitrary filesystem paths. All paths are resolved relative to the configured workspace root (`--workspace-root` or `RELOG_API_WORKSPACE_ROOT`). Path traversal (`../`) is rejected with HTTP 400.
- **Dry-Run Only:** The API generates reviewable diffs only; automated patch application is intentionally omitted from the API surface.
- **Bounded Retention:** In-memory scan storage enforces a FIFO limit (100 scans max) to prevent unbounded memory growth.

---

## 7. Example Finding & Generated Diff

When auditing `examples/sample_fastapi_app/app/main.py`:

### Finding RL-001: Swallowed Exception
```text
Finding ID:   RL-001
Category:     swallowed_exception
Status:       confirmed_local_gap (Severity: high, Confidence: 95%)
Location:     app/main.py:25-26 (in `get_user_profile`)
Explanation:  Exception `ValueError` is swallowed with `pass` without logging or re-raising.
Evidence:     {'handler_action': 'pass', 'caught_exception': 'ValueError', 'has_logging': False}
Limitations:  Local file analysis only. Absence of a local logger does not prove absence of 
              framework middleware or external tracing sidecars.
```

### Generated Unified Diff
Relog uses **LibCST** to inject instrumentation at the exact handler location, preserving comments, blank lines, and indentation:

```diff
--- a/app/main.py
+++ b/app/main.py
@@ -23,6 +23,7 @@
              raise ValueError(f"Invalid user_id: {user_id}")
          return {"user_id": user_id, "username": f"user_{user_id}"}
      except ValueError:
+        logger.exception("operation.failed")
          pass
      return None
```

---

## 8. LLM Configuration & Privacy Disclosure

Relog's primary engine is 100% deterministic and operates offline. For complex or uncertain code paths, optional LLM reasoning can be enabled.

### Privacy & Data Sanitization:
1. **Explicit Opt-in:** LLM reasoning is never triggered unless `--llm` is explicitly supplied.
2. **Local Credential Redaction:** Before any snippet leaves the machine, regex-based redactors scrub API keys, JWTs, bearer tokens, passwords, database URLs, and authorization headers.
3. **Bounded Snippet Windows:** Relog transmits only a narrow window of source lines around the candidate handler (maximum 30 lines), never entire files or project directories.
4. **Prompt Injection Defense:** Source code is delimited as untrusted data blocks with strict system instructions prohibiting prompt instruction hijacking.
5. **Pydantic Schema Validation:** LLM responses are validated against a strict schema. Hallucinations or mismatched finding IDs are automatically rejected, falling back to static analysis.

### Provider Setup

Relog supports any OpenAI-compatible API endpoint:

```bash
# Environment variables:
export RELOG_LLM_API_KEY="sk-..."
export RELOG_LLM_BASE_URL="https://api.openai.com/v1"   # Optional, defaults to OpenAI
export RELOG_LLM_MODEL="gpt-4o-mini"                    # Optional, defaults to gpt-4o-mini

# Run scan with LLM evaluation:
python -m relog scan ./my_project --llm
```

---

## 9. Safety Model & Human Approval Workflow

Relog enforces a strict defense-in-depth security model:

1. **Path Containment:** Patches cannot escape repository boundaries. Path traversal (`../`) and out-of-tree symlinks are rejected with `PathSecurityError`.
2. **Atomic Writes:** File updates are written to temporary sibling files and atomically renamed with original permissions preserved (`0o644`, etc.).
3. **AST Control-Flow Invariance:** Patch validator compares the original and transformed ASTs. If any return statement, raise statement, or control-flow branch is modified or removed, the patch is rejected.
4. **Secret Injection Prevention:** Proposed log messages are statically checked against credential patterns. Relog rejects injecting variable interpolations involving passwords, tokens, or raw request payloads.
5. **Ruff Diff Checking:** Generated code is linted with Ruff to ensure formatting and PEP 8 compliance.
6. **Isolated Test Execution (Opt-In Only):** If `--run-tests` is requested to verify test suites after patching, execution runs in an isolated ephemeral Docker container (`python:3.11-slim`) with unprivileged user permissions and network disabled.

---

## 10. Benchmark Methodology & Measured Results

Relog includes a 40-scenario benchmark suite in `benchmarks/corpus/` accompanied by an explicit ground truth dataset (`benchmarks/ground_truth.json`).

Scenarios evaluate diverse patterns:
- True Positives: Swallowed exceptions with `pass`, fallback `None`/`False` returns, vague logging strings, unhandled database and HTTP boundaries.
- True Negatives: Handlers with `logger.exception()`, re-raised exceptions, custom logger classes, context-rich logging.
- Complex Handlers: Nested try/except blocks, multiple except clauses, finally blocks, and async coroutines.

### Measured Evaluation Results

```bash
python -m relog benchmark
```

| Evaluation Metric | Measured Value | Target | Status |
| :--- | :--- | :--- | :--- |
| **Corpus Scenarios Evaluated** | 40 scenarios | 40 scenarios | PASSED |
| **Precision** | **100.0%** | $\ge 80.0\%$ | PASSED |
| **Recall** | **100.0%** | $\ge 80.0\%$ | PASSED |
| **F1 Score** | **100.0%** | $\ge 80.0\%$ | PASSED |
| **Patch Syntax Invariant Rate** | **100.0%** | 100.0% | PASSED |
| **Patch Control-Flow Invariant Rate** | **100.0%** | 100.0% | PASSED |

*All results reflect actual runs on the current test corpus without mocked metrics.*

---

## 11. Known Limitations & Future Work

### Current Limitations:
- **Local AST Scope:** Relog audits local function and file boundaries. It cannot prove whether an outer framework decorator (e.g. FastAPI middleware or Celery task retry handler) captures an unhandled exception further up the stack.
- **Dynamic Logging Calls:** Custom logging wrappers that do not follow standard logging conventions (`logger.info`, `logger.error`, `logger.exception`, `logging.*`) may not be recognized without explicit configuration.
- **Python Language Only:** Current parser and instrumenter implementations target Python 3.11–3.13.

### Roadmap & Future Enhancements:
- Configuration file (`.relog.toml`) support for custom logger factory names and severity thresholds.
- GitHub Actions CI workflow action for automated PR comments on diagnostic gaps.
- Support for OpenTelemetry tracing span injection (`tracer.start_as_current_span`).
- Optional read-only web dashboard (Phase 11).

---

## 12. Visual Assets

CLI outputs use Rich tables and panels in your terminal. Terminal recordings and demo screenshots will be added to `docs/assets/` in future releases.
