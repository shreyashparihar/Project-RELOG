def nested_op():
    try:
        try:
            parse()
        except ValueError:
            pass
    except Exception:
        pass
