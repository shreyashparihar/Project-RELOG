def lookup(store: dict, key: str):
    try:
        val = store[key]
    except KeyError:
        pass
