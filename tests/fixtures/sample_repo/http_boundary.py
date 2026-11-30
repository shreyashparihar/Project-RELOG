import requests


def get_exchange_rate(pair: str) -> dict:
    """External HTTP boundary call without local try block."""
    response = requests.get(f"https://api.example.com/rates/{pair}")
    return response.json()

