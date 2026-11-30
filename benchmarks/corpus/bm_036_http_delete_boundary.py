import requests

def delete_item(url: str):
    return requests.delete(url)
