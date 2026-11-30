def get_count():
    try:
        return fetch_metric()
    except Exception:
        return 0
