def process_data(data: str) -> int:
    """Exception swallowed with pass and no logging."""
    try:
        return int(data)
    except ValueError:
        pass
    return 0

