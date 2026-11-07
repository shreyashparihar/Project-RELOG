# Phase 8 — Benchmark and Evaluation

## Goal

Measure TraceGuard honestly. Build a small labelled benchmark of Python snippets/repositories and compare deterministic analysis with hybrid LLM-assisted analysis. Do not invent results or optimize only for a single fixture.

## Prompt for Antigravity

Read `00_PROJECT_SPEC.md` and inspect the implemented scanner, detectors, observability analyzer and optional LLM stage. Implement only Phase 8.

### Benchmark design

1. Create a benchmark corpus of approximately 40 small, self-contained Python scenarios. Each fixture should be isolated and easy to inspect.
2. Include both positive and negative examples. At minimum cover:
   - swallowed exception with `pass`;
   - swallowed exception with `return None`;
   - swallowed exception with `return False`;
   - exception logged with `logger.exception`;
   - exception logged with `logging.exception`;
   - exception logged and re-raised;
   - exception re-raised without local log;
   - exception handled by a recognizable global handler;
   - vague error log;
   - external HTTP call with a local handler;
   - external HTTP call with propagation;
   - database commit failure handling;
   - background task error handling;
   - no-failure-boundary simple function;
   - potential sensitive-data logging.
3. For each fixture, create a machine-readable ground-truth label and a short rationale. Labels must distinguish `confirmed_local_gap`, `needs_review`, `already_instrumented` and `informational`.
4. Keep benchmark fixtures separate from the source code being analyzed by unit tests where appropriate.
5. Ensure the expected labels are reviewed manually and documented. Do not generate labels using the same detector being evaluated.

### Experiments

Compare:

- deterministic/rule-based analyzer only;
- LLM-only assessment on the same bounded snippets (only if feasible and clearly labelled as an experimental baseline);
- hybrid analyzer (static evidence plus LLM reasoning).

If LLM API access is unavailable, still complete the deterministic benchmark and leave the LLM comparison as “not run”. Do not fabricate it.

### Metrics

For a clearly defined binary task (e.g. detect `confirmed_local_gap` versus not-confirmed), calculate:

- TP, FP, TN, FN;
- precision = TP / (TP + FP);
- recall = TP / (TP + FN);
- F1 = 2 * precision * recall / (precision + recall).

Handle zero denominators explicitly. Also report per-status classification counts and confusion matrix where applicable.

For patching, measure separately:

- patch generation success rate on supported fixtures;
- syntax validation success rate;
- patch invariant success rate;
- whether tests pass on the controlled fixture (where tests are safe and locally authored).

Do not mix detection metrics with patch metrics. Do not claim a patch is correct merely because it parses.

### Reproducibility

- Add a single command such as `python -m benchmarks.evaluate` or `traceguard benchmark`.
- Emit JSON results and a Markdown summary.
- Record TraceGuard version, benchmark version, model/provider identifier if used (never the API key), and the timestamp.
- Ensure repeatable deterministic results for the rule-only analyzer.

### Acceptance criteria

- At least 40 labelled scenarios exist, or document why a smaller initial set was necessary and create a plan to expand it.
- Evaluation can be rerun from a documented command.
- Metrics are computed from actual predictions and ground truth.
- README examples use the actual measured output, not expected or fabricated values.
- Limitations and ambiguous labels are documented.
- `pytest` and `ruff check .` pass.

Stop after Phase 8.
