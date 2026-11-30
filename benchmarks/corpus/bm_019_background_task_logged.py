import logging
logger = logging.getLogger(__name__)

async def background_worker():
    try:
        await do_job()
    except Exception:
        logger.exception('Background job encountered failure')
