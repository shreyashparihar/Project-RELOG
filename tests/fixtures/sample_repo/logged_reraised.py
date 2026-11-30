import logging

logger = logging.getLogger(__name__)


def perform_transfer(account_id: str, amount: float) -> None:
    """Exception logged with logger.exception and re-raised."""
    try:
        if amount <= 0:
            raise ValueError("Invalid amount")
    except Exception:
        logger.exception("Transfer failed for account %s", account_id)
        raise

