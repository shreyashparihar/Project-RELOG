import logging
logger = logging.getLogger(__name__)

def auth():
    try:
        verify()
    except Exception:
        logger.warning('err')
