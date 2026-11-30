def process():
    try:
        1 / 0
    except ZeroDivisionError as err:
        raise RuntimeError('Calculation failure') from err
