import httpx

def submit(data: dict):
    return httpx.post('https://api.example.com', json=data)
