async def async_fetch():
    try:
        await external_fetch()
    except Exception:
        pass
