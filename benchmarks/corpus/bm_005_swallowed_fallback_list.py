def get_items():
    try:
        return query_list()
    except Exception:
        return []
