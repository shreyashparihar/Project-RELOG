import logging
logger = logging.getLogger(__name__)

def run():
    try:
        1 / 0
    except ZeroDivisionError:
        logger.exception('Math error occurred')
