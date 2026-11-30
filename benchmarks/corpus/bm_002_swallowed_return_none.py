def compute():
    try:
        return 100 / 0
    except ZeroDivisionError:
        return None
