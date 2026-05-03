"""
Zone Confidence Engine — Zero Creativity | Zero Hallucination
==============================================================
Computes a deterministic 0..1 probability for each trade zone:
    Entry | TP1 | TP2 | TP3

When any zone's probability >= LOCK_THRESHOLD (0.90) it is marked
`decided = True` — meaning every confirming layer has aligned and the
zone is treated as locked.

NO randomness. NO model calls. NO hallucination.
Pure formula on pipeline data already produced upstream.
"""

LOCK_THRESHOLD = 0.90


def _empty_zones() -> dict:
    return {
        "entry": 0.0, "tp1": 0.0, "tp2": 0.0, "tp3": 0.0,
        "decided": {"entry": False, "tp1": False, "tp2": False, "tp3": False},
        "factors": {},
        "lock_threshold": LOCK_THRESHOLD,
    }


def _clip(x: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, x))


def compute_zones(
    signal: dict,
    market: dict,
    traps: dict,
    timing: dict,
    sentiment: dict,
    correlation: dict,
) -> dict:
    direction = signal.get("direction", "WAIT")
    price = market.get("xauusd", 0) or 0

    if direction not in ("BUY", "SELL") or price <= 0:
        return _empty_zones()

    # ── Raw factors (all already 0..1 or normalizable) ───────────────────────
    sig_conf   = float(signal.get("confidence", 0))     # 0..1
    sig_score  = abs(float(signal.get("score", 0)))     # 0..1
    trap_safety = 1.0 - float(traps.get("score", 0))    # 1=safe, 0=danger
    trap_safety = _clip(trap_safety)
    pressure   = float(timing.get("pressure", 0))       # 0..1
    vol        = float(market.get("volatility", 0))     # ~0..0.5

    # Sentiment alignment with signal direction
    sent_label = sentiment.get("label", "neutral")
    if (direction == "BUY"  and sent_label == "bullish") or \
       (direction == "SELL" and sent_label == "bearish"):
        sent_align = 1.0
    elif sent_label == "neutral":
        sent_align = 0.5
    else:
        sent_align = 0.0

    # USD weakness alignment
    usd_weak = correlation.get("usd_weakness", 0)
    if direction == "BUY":
        usd_align = 1.0 if usd_weak == 1 else 0.4
    else:  # SELL
        usd_align = 1.0 if usd_weak == 0 else 0.4

    # Price momentum alignment
    mom = float(correlation.get("price_momentum", 0))
    if direction == "BUY":
        mom_align = 1.0 if mom > 0 else (0.55 if mom == 0 else 0.25)
    else:
        mom_align = 1.0 if mom < 0 else (0.55 if mom == 0 else 0.25)

    # ── ENTRY ZONE confidence (weighted average — every weight is fixed) ────
    entry_conf = (
        sig_conf    * 0.30 +
        sig_score   * 0.15 +
        trap_safety * 0.20 +
        sent_align  * 0.10 +
        usd_align   * 0.10 +
        mom_align   * 0.10 +
        _clip(pressure * 1.5) * 0.05
    )
    entry_conf = _clip(entry_conf)

    # ── TARGET zones — entry confidence × distance decay × vol/pressure boost
    tps = signal.get("take_profit") or [None, None, None]
    daily_range = price * 0.0085  # same constant the predictor uses

    def tp_prob(tp_price):
        if tp_price is None or daily_range <= 0:
            return 0.0
        # How many daily-range multiples away?
        atr_mult = abs(tp_price - price) / daily_range
        # Exponential decay — each daily-range step keeps 55% of probability
        decay = 0.55 ** atr_mult
        # Volatility helps reach further targets (capped 1.4x)
        vol_boost = 1.0 + min(vol * 1.5, 0.4)
        # Building/imminent pressure boosts target probability
        pressure_boost = 1.0 + pressure * 0.15
        return _clip(entry_conf * decay * vol_boost * pressure_boost)

    tp1 = tp_prob(tps[0] if len(tps) > 0 else None)
    tp2 = tp_prob(tps[1] if len(tps) > 1 else None)
    tp3 = tp_prob(tps[2] if len(tps) > 2 else None)

    # Maintain monotonic order — TP further away can never be more likely
    tp2 = min(tp2, tp1)
    tp3 = min(tp3, tp2)

    return {
        "entry": round(entry_conf, 4),
        "tp1":   round(tp1, 4),
        "tp2":   round(tp2, 4),
        "tp3":   round(tp3, 4),
        "decided": {
            "entry": entry_conf >= LOCK_THRESHOLD,
            "tp1":   tp1        >= LOCK_THRESHOLD,
            "tp2":   tp2        >= LOCK_THRESHOLD,
            "tp3":   tp3        >= LOCK_THRESHOLD,
        },
        "factors": {
            "signal_conf":   round(sig_conf, 3),
            "signal_score":  round(sig_score, 3),
            "trap_safety":   round(trap_safety, 3),
            "sent_align":    round(sent_align, 3),
            "usd_align":     round(usd_align, 3),
            "mom_align":     round(mom_align, 3),
            "pressure":      round(pressure, 3),
            "volatility":    round(vol, 4),
        },
        "lock_threshold": LOCK_THRESHOLD,
    }
