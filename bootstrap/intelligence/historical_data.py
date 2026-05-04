"""
Bulk historical OHLC fetcher for backtesting.

Pulls 2 years of daily bars for the four pillars from Yahoo Finance,
aligns them by trading day, and caches the result on disk.
"""

import os
import sys
import time
from typing import Optional

import requests

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from atomic_json import read_json, write_json  # noqa: E402
from logging_config import get_logger  # noqa: E402

log = get_logger("historical_data")

_BASE = os.path.dirname(os.path.dirname(__file__))
CACHE_FILE = os.path.join(_BASE, "data", "historical_cache.json")

YF_BASE = "https://query1.finance.yahoo.com/v8/finance/chart"
YF_HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; AI-Gold-Intel/1.0)"}
YF_TIMEOUT = 10
HIST_TTL   = 12 * 3600
MAX_BARS   = 520

SYMBOLS = {
    "gold":  "GC=F",
    "tnx":   "^TNX",
    "vix":   "^VIX",
    "dxy":   "DX-Y.NYB",
}


def _yf_history(symbol: str, rng: str = "2y") -> Optional[list[dict]]:
    try:
        resp = requests.get(
            f"{YF_BASE}/{symbol}",
            params={"interval": "1d", "range": rng},
            headers=YF_HEADERS,
            timeout=YF_TIMEOUT,
        )
        if resp.status_code != 200:
            log.warning("yahoo history %s status=%s", symbol, resp.status_code)
            return None
        body = resp.json()
        result = (body.get("chart", {}).get("result") or [None])[0]
        if not result:
            return None
        ts = result.get("timestamp") or []
        q = result["indicators"]["quote"][0]
        bars = []
        for i, t in enumerate(ts):
            o, h, l, c = q["open"][i], q["high"][i], q["low"][i], q["close"][i]
            if None in (o, h, l, c):
                continue
            bars.append({
                "t": int(t),
                "o": float(o), "h": float(h),
                "l": float(l), "c": float(c),
            })
        return bars
    except Exception as e:
        log.warning("yahoo history %s failed: %s", symbol, e)
        return None


def fetch_all_history(rng: str = "2y", force: bool = False) -> dict:
    cache = read_json(CACHE_FILE, default={})
    now = time.time()
    if (
        not force
        and cache.get("range") == rng
        and now - cache.get("fetched_at", 0) < HIST_TTL
        and cache.get("series")
        and len(cache["series"]) == len(SYMBOLS)
    ):
        return cache

    series = {}
    for name, sym in SYMBOLS.items():
        bars = _yf_history(sym, rng)
        if bars:
            series[name] = bars
            log.info("history %s -> %d bars", name, len(bars))
        else:
            log.warning("history %s missing", name)

    payload = {
        "fetched_at": now,
        "range": rng,
        "series": series,
        "symbols": SYMBOLS,
    }
    write_json(CACHE_FILE, payload)
    return payload


def aligned_dataset(rng: str = "2y", force: bool = False) -> list[dict]:
    hist = fetch_all_history(rng, force=force)
    series = hist.get("series") or {}
    if "gold" not in series:
        return []

    def by_day(bars):
        out = {}
        for b in bars:
            day = time.strftime("%Y-%m-%d", time.gmtime(b["t"]))
            out[day] = b
        return out

    gold_d = by_day(series["gold"])
    tnx_d  = by_day(series.get("tnx", []))
    vix_d  = by_day(series.get("vix", []))
    dxy_d  = by_day(series.get("dxy", []))

    rows = []
    for day in sorted(gold_d.keys()):
        g = gold_d[day]
        row = {
            "date": day,
            "gold": {"o": g["o"], "h": g["h"], "l": g["l"], "c": g["c"]},
            "tnx":  tnx_d.get(day, {}).get("c"),
            "vix":  vix_d.get(day, {}).get("c"),
            "dxy":  dxy_d.get(day, {}).get("c"),
        }
        rows.append(row)
    return rows
