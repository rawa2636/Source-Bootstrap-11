"""
Real Macro Data Layer — zero API keys, free public sources.

Unified fetcher for the macro pillars that actually move gold:
  * Gold daily OHLC (60 days)  → real ATR, real ranges, real swings
  * US 10-Year Treasury yield  → real-yields proxy
  * VIX                        → risk-on / risk-off regime
  * DXY (Yahoo-side fallback)  → backup for the existing Stooq feed
"""

import os
import sys
import time
from typing import Optional

import requests

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from atomic_json import read_json, write_json  # noqa: E402
from logging_config import get_logger  # noqa: E402

log = get_logger("macro_data")

_BASE = os.path.dirname(os.path.dirname(__file__))
CACHE_FILE = os.path.join(_BASE, "data", "macro_cache.json")

YF_BASE = "https://query1.finance.yahoo.com/v8/finance/chart"
YF_HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; AI-Gold-Intel/1.0)"}
YF_TIMEOUT = 6

OHLC_TTL = 3600
SPOT_TTL = 300

GOLD_SYMBOL = "GC=F"
TNX_SYMBOL = "^TNX"
VIX_SYMBOL = "^VIX"
DXY_SYMBOL = "DX-Y.NYB"


def _load_cache() -> dict:
    data = read_json(CACHE_FILE, default={})
    return data if isinstance(data, dict) else {}


def _save_cache(cache: dict) -> None:
    write_json(CACHE_FILE, cache)


def _yf_chart(symbol: str, interval: str = "1d", rng: str = "60d") -> Optional[dict]:
    try:
        url = f"{YF_BASE}/{symbol}"
        resp = requests.get(
            url,
            params={"interval": interval, "range": rng},
            headers=YF_HEADERS,
            timeout=YF_TIMEOUT,
        )
        if resp.status_code != 200:
            log.warning("yahoo %s returned status=%s", symbol, resp.status_code)
            return None
        body = resp.json()
        result = (body.get("chart", {}).get("result") or [None])[0]
        if not result:
            return None
        return result
    except Exception as e:
        log.warning("yahoo %s fetch failed: %s", symbol, e)
        return None


def _cached_or_fetch(key: str, ttl: int, fetcher) -> Optional[dict]:
    cache = _load_cache()
    entry = cache.get(key)
    now = time.time()
    if entry and now - entry.get("ts", 0) < ttl and entry.get("payload") is not None:
        return entry["payload"]
    payload = fetcher()
    if payload is not None:
        cache[key] = {"ts": now, "payload": payload}
        _save_cache(cache)
        return payload
    if entry and entry.get("payload") is not None:
        return entry["payload"]
    return None


def _extract_ohlc(result: dict) -> dict | None:
    try:
        ts = result.get("timestamp") or []
        q = result["indicators"]["quote"][0]
        opens = q.get("open") or []
        highs = q.get("high") or []
        lows = q.get("low") or []
        closes = q.get("close") or []
        candles = []
        for i, t in enumerate(ts):
            o, h, l, c = opens[i], highs[i], lows[i], closes[i]
            if None in (o, h, l, c):
                continue
            candles.append({"t": int(t), "o": float(o), "h": float(h), "l": float(l), "c": float(c)})
        if not candles:
            return None
        meta = result.get("meta", {})
        return {
            "symbol": meta.get("symbol"),
            "currency": meta.get("currency"),
            "regular_market_price": meta.get("regularMarketPrice"),
            "previous_close": meta.get("chartPreviousClose"),
            "candles": candles,
        }
    except (KeyError, IndexError, TypeError, ValueError):
        return None


def fetch_gold_ohlc(days: int = 60) -> dict | None:
    rng = f"{max(7, min(days, 365))}d"
    def _do():
        result = _yf_chart(GOLD_SYMBOL, "1d", rng)
        return _extract_ohlc(result) if result else None
    return _cached_or_fetch(f"gold_ohlc_{rng}", OHLC_TTL, _do)


def _fetch_spot(symbol: str, key: str) -> dict | None:
    def _do():
        result = _yf_chart(symbol, "1d", "30d")
        if not result:
            return None
        meta = result.get("meta", {})
        last = meta.get("regularMarketPrice")
        prev = meta.get("chartPreviousClose")
        if last is None:
            return None
        change_pct = None
        if prev and prev > 0:
            change_pct = (last - prev) / prev
        return {
            "symbol": meta.get("symbol", symbol),
            "value": float(last),
            "previous_close": float(prev) if prev is not None else None,
            "change_pct": round(change_pct, 6) if change_pct is not None else None,
        }
    return _cached_or_fetch(key, SPOT_TTL, _do)


def fetch_yield_10y() -> dict | None:
    return _fetch_spot(TNX_SYMBOL, "yield_10y")


def fetch_vix() -> dict | None:
    return _fetch_spot(VIX_SYMBOL, "vix")


def fetch_dxy_yahoo() -> dict | None:
    return _fetch_spot(DXY_SYMBOL, "dxy_yahoo")


def compute_atr_pct(ohlc: dict, period: int = 14) -> Optional[float]:
    if not ohlc:
        return None
    candles = ohlc.get("candles") or []
    if len(candles) < period + 1:
        return None
    trs = []
    prev_close = candles[0]["c"]
    for c in candles[1:]:
        tr = max(
            c["h"] - c["l"],
            abs(c["h"] - prev_close),
            abs(c["l"] - prev_close),
        )
        trs.append(tr)
        prev_close = c["c"]
    atr = sum(trs[:period]) / period
    for tr in trs[period:]:
        atr = (atr * (period - 1) + tr) / period
    last_close = candles[-1]["c"]
    if last_close <= 0:
        return None
    return atr / last_close


def macro_snapshot() -> dict:
    ohlc = fetch_gold_ohlc(60)
    yld = fetch_yield_10y()
    vix = fetch_vix()
    dxy = fetch_dxy_yahoo()
    atr_pct = compute_atr_pct(ohlc, period=14) if ohlc else None
    return {
        "gold_ohlc": {
            "symbol": ohlc.get("symbol") if ohlc else None,
            "candles": len(ohlc.get("candles") or []) if ohlc else 0,
            "last_close": (ohlc.get("candles") or [{}])[-1].get("c") if ohlc else None,
            "previous_close": ohlc.get("previous_close") if ohlc else None,
            "atr14_pct": round(atr_pct, 6) if atr_pct is not None else None,
        } if ohlc else None,
        "yield_10y": yld,
        "vix": vix,
        "dxy_yahoo": dxy,
    }
