# Sample Demonstration Application

This directory contains a deliberately compact demonstration application used to illustrate Relog's diagnostic readiness auditing, error observability analysis, and safe patch generation capabilities.

> **Note:** This repository is an educational and benchmarking test fixture, not a production application. It does not require external services, live databases, or third-party cloud credentials.

## Case Studies Included

1. **Swallowed Exception (`get_user_profile` in `app/main.py`)**
   - Catches `ValueError` and executes `pass` without telemetry or re-raising.
   - **Relog Classification:** `confirmed_local_gap` (Severity: `HIGH`).
   - **Remediation:** Automated safe patch generation (`relog patch`).

2. **Logged and Re-raised Exception (`process_payment` in `app/main.py`)**
   - Catches `RuntimeError`, records traceback and parameters via `logger.exception()`, and re-raises to caller.
   - **Relog Classification:** `already_instrumented` (Severity: `LOW`).
   - **Remediation:** None required (patch generation safely refused).

3. **Uncertain Propagated Exception (`sync_inventory_item` in `app/main.py`)**
   - Catches `KeyError` and immediately re-raises without local logging.
   - **Relog Classification:** `needs_review` (Severity: `MEDIUM`).
   - **Remediation:** Manual recommendation to check outer boundary logging.

4. **External Database Boundary (`fetch_database_record` in `app/main.py`)**
   - Executes SQL queries against a database connection.
   - **Relog Classification:** `informational` (Severity: `LOW`).
   - **Remediation:** Informational notice to verify telemetry at external integration points.

## Running Tests

From this directory:

```bash
python -m pytest tests/
```

