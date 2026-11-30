import logging
logger = logging.getLogger(__name__)

def execute():
    try:
        action()
    except Exception:
        logger.exception('Execution error')
        raise
