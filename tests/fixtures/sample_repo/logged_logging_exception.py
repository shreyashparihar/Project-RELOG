import logging


def calculate_stats(numbers: list[float]) -> float:
    """Exception logged with logging.exception and returning fallback."""
    try:
        return sum(numbers) / len(numbers)
    except ZeroDivisionError:
        logging.exception("Failed to calculate stats: division by zero")
        return 0.0

