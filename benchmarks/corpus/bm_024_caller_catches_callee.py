import logging
logger = logging.getLogger(__name__)

def sub_task():
    raise ValueError('Inner error')

def main_task():
    try:
        sub_task()
    except ValueError:
        logger.exception('Caught sub_task error')
