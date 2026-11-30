import logging
logger = logging.getLogger(__name__)

def handle():
    try:
        process()
    except Exception:
        logger.warning('failed')
