"""Sample FastAPI application fixture for demonstrating Relog diagnostic readiness analysis.

This fixture deliberately models common failure-handling patterns encountered
in backend applications to showcase Relog's static AST analysis, observability
auditing, and safe patch generation capabilities.
"""

import logging
import sqlite3
from typing import Any

logger = logging.getLogger(__name__)


def get_user_profile(user_id: int) -> dict[str, Any] | None:
    """Case 1: Swallowed exception (Confirmed Local Gap).

    Silently suppresses ValueError with `pass` and does not log or re-raise.
    If invalid input or downstream parsing fails, all diagnostic context is lost.
    """
    try:
        if user_id <= 0:
            raise ValueError(f"Invalid user_id: {user_id}")
        return {"user_id": user_id, "username": f"user_{user_id}"}
    except ValueError:
        pass
    return None


def process_payment(amount: float) -> bool:
    """Case 2: Correctly logged and re-raised exception (Already Instrumented).

    Catches RuntimeError, captures exception context with `logger.exception()`,
    and re-raises to outer error handlers. Relog recognizes that telemetry is
    already present and will not generate a redundant patch.
    """
    try:
        if amount <= 0.0:
            raise RuntimeError(f"Payment amount must be positive, got {amount}")
        return True
    except RuntimeError:
        logger.exception("Failed to process payment transaction for amount: %s", amount)
        raise


def sync_inventory_item(item_id: str, catalog: dict[str, Any]) -> Any:
    """Case 3: Uncertain propagated exception (Needs Review).

    Re-raises KeyError without local logging. Relog identifies this as an
    error-propagation boundary and checks whether caller context captures it.
    Because global coverage cannot be proven locally, it is flagged for review.
    """
    try:
        return catalog[item_id]
    except KeyError:
        raise


def fetch_database_record(record_id: int) -> dict[str, Any]:
    """Case 4: External API / Database boundary (Informational).

    Interacts with a database engine via SQL execution. Relog marks external
    service boundaries as informational so developers can verify failure coverage
    without asserting false defects.
    """
    connection = sqlite3.connect(":memory:")
    cursor = connection.cursor()
    cursor.execute("SELECT 1")
    connection.close()
    return {"record_id": record_id, "status": "active"}

