def validate():
    try:
        verify_signature()
    except Exception:
        return False
