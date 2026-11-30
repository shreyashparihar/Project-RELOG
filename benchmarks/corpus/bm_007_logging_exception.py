import logging

def run():
    try:
        1 / 0
    except ZeroDivisionError:
        logging.exception('Math error occurred')
