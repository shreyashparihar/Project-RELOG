class DomainError(Exception):
    pass

def workflow():
    try:
        raise DomainError('Failure')
    except DomainError:
        pass
