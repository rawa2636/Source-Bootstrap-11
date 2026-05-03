"""
Macro correlation analyzer for XAUUSD.

Consumes real macro pillars:
  * `usd_weakness` — from real DXY (Stooq `dx.f`, with Yahoo as backup)
  * `price_momentum` — from the rolling tick-price history
  * `yield_10y` + `real_yields_proxy_change` — from Yahoo `^TNX`
  * `vix` + `risk_regime` — from Yahoo `^VIX`
"""

import time
import requests

from intelligence import price_history
from intelligence.macro_data import fetch_yield_10y, fetch_vix, fetch_dxy_yahoo

DXY_URL = "https://stooq.com/q/l/?s=dx.f&f=sd2t2ohlcvn&h&e=csv"
DXY_HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; AI-Gold-Intel/1.0)"}
DXY_TIMEOUT = 4
DXY_CACHE_TTL = 300

_dxy_cache = {"ts": 0, "value": None, "change_pct": None, "status": "init"}


def _parse_dxy_csv(body: str) -> dict | None:
    lines = [ln.strip() for ln in body.splitlines() if ln.strip()]
    if len(lines) < 2:
        return None
    header = [h.strip().lower() for h in lines[0].split(",")]
    row = [c.strip() for c in lines[1].split(",")]
    if len(row) != len(header):
        return None
    rec = dict(zip(header, row))
    try:
        close = float(rec.get("close", "nan"))
        opn = float(rec.get("open", "nan"))
    except ValueError:
        return None
    if close <= 0 or opn <= 0:
        return None
    return {"close": close, "open": opn, "change_pct": (close - opn) / opn}


def fetch_dxy() -> dict:
    now = time.time()
    if _dxy_cache["value"] is not None and now - _dxy_cache["ts"] < DXY_CACHE_TTL:
        return dict(_dxy_cache)
    try:
        resp = requests.get(DXY_URL, timeout=DXY_TIMEOUT, headers=DXY_HEADERS)
        if resp.status_code == 200:
            parsed = _parse_dxy_csv(resp.text)
            if parsed:
                _dxy_cache.update({
                    "ts": now,
                    "value": round(parsed["close"], 4),
                    "change_pct": round(parsed["change_pct"], 6),
                    "status": "live_stooq",
                })
                return dict(_dxy_cache)
    except Exception:
        pass

    yahoo = fetch_dxy_yahoo()
    if yahoo and yahoo.get("value"):
        _dxy_cache.update({
            "ts": now,
            "value": round(yahoo["value"], 4),
            "change_pct": yahoo.get("change_pct"),
            "status": "live_yahoo",
        })
        return dict(_dxy_cache)

    if _dxy_cache["value"] is not None:
        cached = dict(_dxy_cache)
        cached["status"] = "stale"
        return cached
    return {"ts": now, "value": None, "change_pct": None, "status": "unavailable"}


def analyze_correlation(market: dict) -> dict:
    dxy = fetch_dxy()
    dxy_change = dxy.get("change_pct")
    if dxy_change is None:
        usd_weakness = 0
        usd_weakness_strength = 0.0
        usd_source = "unavailable"
    else:
        usd_weakness = 1 if dxy_change < -0.0005 else 0
        usd_weakness_strength = round(min(abs(dxy_change) * 200, 1.0), 4)
        usd_source = dxy.get("status", "live")

    mom_pct = price_history.momentum_pct(window=20)
    if mom_pct is None:
        momentum = 0
        momentum_pct_value = 0.0
        momentum_source = "warming_up"
    else:
        if mom_pct > 0.001:
            momentum = 1
        elif mom_pct < -0.001:
            momentum = -1
        else:
            momentum = 0
        momentum_pct_value = round(mom_pct, 6)
        momentum_source = "history"

    yld = fetch_yield_10y()
    vix = fetch_vix()

    if yld and yld.get("change_pct") is not None:
        yc = yld["change_pct"]
        if yc < -0.005:
            yield_signal, yield_signal_strength = "BULLISH_GOLD", min(1.0, abs(yc) * 50)
        elif yc > 0.005:
            yield_signal, yield_signal_strength = "BEARISH_GOLD", min(1.0, abs(yc) * 50)
        else:
            yield_signal, yield_signal_strength = "NEUTRAL", 0.0
    else:
        yield_signal, yield_signal_strength = "UNAVAILABLE", 0.0

    if vix and vix.get("value") is not None:
        v = vix["value"]
        vix_change = vix.get("change_pct") or 0
        if v >= 25 or vix_change > 0.10:
            risk_regime = "RISK_OFF"
            risk_regime_strength = min(1.0, max((v - 20) / 15, vix_change * 5))
        elif v <= 15 and vix_change < 0:
            risk_regime = "RISK_ON"
            risk_regime_strength = min(1.0, (15 - v) / 10)
        else:
            risk_regime = "NEUTRAL"
            risk_regime_strength = 0.0
    else:
        risk_regime = "UNAVAILABLE"
        risk_regime_strength = 0.0

    realized = market.get("volatility", 0) or 0
    if realized > 0.004:
        vol_regime = "high"
    elif realized > 0.0015:
        vol_regime = "medium"
    else:
        vol_regime = "low"

    return {
        "usd_weakness": usd_weakness,
        "usd_weakness_strength": usd_weakness_strength,
        "usd_source": usd_source,
        "dxy_value": dxy.get("value"),
        "dxy_change_pct": dxy_change,

        "price_momentum": momentum,
        "price_momentum_pct": momentum_pct_value,
        "momentum_source": momentum_source,

        "yield_10y": yld.get("value") if yld else None,
        "yield_10y_change_pct": yld.get("change_pct") if yld else None,
        "yield_signal": yield_signal,
        "yield_signal_strength": round(yield_signal_strength, 4),

        "vix": vix.get("value") if vix else None,
        "vix_change_pct": vix.get("change_pct") if vix else None,
        "risk_regime": risk_regime,
        "risk_regime_strength": round(risk_regime_strength, 4),

        "volatility_regime": vol_regime,
    }
