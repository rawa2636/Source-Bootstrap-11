import requests

TIMEOUT = 5


def check(url: str) -> bool:
    try:
        r = requests.get(url, timeout=TIMEOUT, allow_redirects=True)
        return r.status_code < 500
    except Exception:
        return False
