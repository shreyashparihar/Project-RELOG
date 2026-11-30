import logging

logger = logging.getLogger(__name__)


def update_profile(user_id: int) -> None:
    """Exception logged with a vague message without exc_info or context."""
    try:
        raise RuntimeError("database unreachable")
    except Exception:
        logger.error("error")

