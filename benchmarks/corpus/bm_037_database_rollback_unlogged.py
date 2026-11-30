def commit_or_rollback(session):
    try:
        session.commit()
    except Exception:
        session.rollback()
        pass
