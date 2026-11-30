import logging
logger = logging.getLogger(__name__)

async def async_fetch():
    try:
        await external_fetch()
    except Exception:
        logger.exception('Async fetch failed')
