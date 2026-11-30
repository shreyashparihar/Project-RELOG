def persist_record(session, record) -> None:
    """Database commit boundary call without local try block."""
    session.add(record)
    session.commit()

