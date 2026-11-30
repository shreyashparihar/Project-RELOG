class App:
    def exception_handler(self, exc_type):
        def decorator(func):
            return func
        return decorator

app = App()

@app.exception_handler(Exception)
def handle_error(request, exc):
    return {'error': 'internal'}
