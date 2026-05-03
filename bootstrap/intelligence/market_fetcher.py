"""
Live XAUUSD spot fetcher with real, history-based volatility.
"""

import requests

from intelligence import price_history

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
            price_history.append_price(price, source=result["source"])

            rv = price_history.realized_volatility_pct(window=30)
            atr = price_history.atr_pct(window=30)

            if rv is None:
                volatility = 0.0
                vol_status = "warming_up"
            else:
                volatility = round(rv, 6)
                vol_status = "live"

            return {
                "xauusd": price,
                "volatility": volatility,
                "atr_pct": round(atr, 6) if atr is not None else None,
                "volatility_status": vol_status,
                "history_points": price_history.stats()["points"],
                "source": result["source"],
                "status": "live",
            }

    return {
        "xauusd": 0,
        "volatility": 0,
        "atr_pct": None,
        "volatility_status": "error",
        "history_points": price_history.stats()["points"],
        "source": "unavailable",
        "status": "error",
    }
