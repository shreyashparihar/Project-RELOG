import logging
logger = logging.getLogger(__name__)

def handle_multiple():
    try:
        do_work()
    except ValueError:
        logger.exception('Value issue')
    except KeyError:
        logger.exception('Key issue')
