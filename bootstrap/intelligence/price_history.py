"""
Persistent rolling price-history store.

Replaces the fake `price % 10` volatility and frozen momentum with
real, statistically-derived numbers from an actual rolling window of
recent XAUUSD spot ticks.

Storage goes through the shared `atomic_json` helper (lock + atomic
replace + fsync) so concurrent writes from the background refresher
and request threads cannot corrupt the file.
"""

import os
import time
import math
from typing import Optional

from atomic_json import read_json, write_json

_BASE = os.path.dirname(os.path.dirname(__file__))
FILE = os.path.join(_BASE, "data", "price_history.json")

MAX_POINTS = 100
MIN_FOR_STATS = 10
MIN_FOR_ATR = 20


def _load() -> list[dict]:
    data = read_json(FILE, default=[])
    return data if isinstance(data, list) else []


def append_price(price: float, source: str = "") -> None:
    if price is None or price <= 0:
        return
    history = _load()
    now = time.time()
    if history and now - history[-1].get("ts", 0) < 5:
        history[-1] = {"ts": now, "price": float(price), "source": source}
    else:
        history.append({"ts": now, "price": float(price), "source": source})
    history = history[-MAX_POINTS:]
    write_json(FILE, history)


def load_history() -> list[dict]:
    return _load()


def _prices(window: Optional[int] = None) -> list[float]:
    h = _load()
    if window is not None:
        h = h[-window:]
    return [p["price"] for p in h if p.get("price", 0) > 0]


def realized_volatility_pct(window: int = 30) -> Optional[float]:
    prices = _prices(window)
    if len(prices) < MIN_FOR_STATS:
        return None
    rets = []
    for i in range(1, len(prices)):
        prev = prices[i - 1]
        if prev > 0:
            rets.append((prices[i] - prev) / prev)
    if len(rets) < 2:
        return None
    mean = sum(rets) / len(rets)
    var = sum((r - mean) ** 2 for r in rets) / (len(rets) - 1)
    return math.sqrt(var)


def atr_pct(window: int = 30) -> Optional[float]:
    prices = _prices(window)
    if len(prices) < MIN_FOR_ATR:
        return None
    moves = [abs(prices[i] - prices[i - 1]) / prices[i - 1] for i in range(1, len(prices)) if prices[i - 1] > 0]
    if not moves:
        return None
    return (sum(moves) / len(moves)) * math.sqrt(len(moves))


def momentum_pct(window: int = 20) -> Optional[float]:
    prices = _prices(window)
    if len(prices) < 5:
        return None
    first = prices[0]
    last = prices[-1]
    if first <= 0:
        return None
    return (last - first) / first


def stats() -> dict:
    h = _load()
    return {
        "points": len(h),
        "oldest_ts": h[0]["ts"] if h else None,
        "newest_ts": h[-1]["ts"] if h else None,
        "newest_price": h[-1]["price"] if h else None,
    }
