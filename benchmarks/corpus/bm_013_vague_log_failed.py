import logging
logger = logging.getLogger(__name__)

def run():
    try:
        action()
    except Exception:
        logger.warning('failed')
