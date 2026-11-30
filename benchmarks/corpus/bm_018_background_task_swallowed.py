async def background_worker():
    while True:
        try:
            await do_job()
        except Exception:
            pass
