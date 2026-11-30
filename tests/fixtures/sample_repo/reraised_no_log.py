def query_endpoint(endpoint: str) -> str:
    """Exception re-raised without local logging."""
    try:
        return f"result from {endpoint}"
    except ConnectionError:
        raise

