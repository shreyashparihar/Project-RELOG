def fetch_user(user_id: int):
    """Exception swallowed with return None and no logging."""
    try:
        return {"id": user_id}
    except Exception:
        return None

