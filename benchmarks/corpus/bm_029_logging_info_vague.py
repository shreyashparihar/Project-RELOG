import logging
logger = logging.getLogger(__name__)

def perform():
    try:
        1 / 0
    except ZeroDivisionError:
        logger.info('error')
