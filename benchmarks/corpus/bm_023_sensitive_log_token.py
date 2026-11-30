import logging
logger = logging.getLogger(__name__)

def authenticate():
    try:
        check()
    except Exception:
        logger.error('failed')
