import logging
logger = logging.getLogger(__name__)

def run():
    try:
        risky()
    except Exception:
        logger.error('Operation failed', exc_info=True)
