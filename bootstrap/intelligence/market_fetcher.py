import requests

GOLD_APIS = [
    "https://api.metals.live/v1/spot/gold",
    "https://api.gold-api.com/price/XAU",
]

TIMEOUT = 5


def _try_metals_live() -> dict | None:
    try:
        data = requests.get("https://api.metals.live/v1/spot/gold", timeout=TIMEOUT).json()
        price = data[0]["price"] if isinstance(data, list) and data else None
        if price:
            return {"price": float(price), "source": "metals.live"}
    except Exception:
        pass
    return None


def _try_gold_api() -> dict | None:
    try:
        data = requests.get("https://api.gold-api.com/price/XAU", timeout=TIMEOUT).json()
        price = data.get("price") or data.get("Price")
        if price:
            return {"price": float(price), "source": "gold-api.com"}
    except Exception:
        pass
    return None


def fetch_market() -> dict:
    for fn in [_try_metals_live, _try_gold_api]:
        result = fn()
        if result and result["price"] > 0:
            price = result["price"]
            return {
                "xauusd": price,
                "volatility": round(abs(price % 10) / 10, 4),
                "source": result["source"],
                "status": "live",
            }

    return {
        "xauusd": 0,
        "volatility": 0,
        "source": "unavailable",
        "status": "error",
    }
