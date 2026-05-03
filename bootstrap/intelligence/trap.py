"""
Trap Engine
Detects bull/bear traps using level proximity, confidence anomalies,
absorption signals, and sentiment divergence.
"""


def run_trap(market: dict, levels: dict, sentiment: dict, orderflow: dict) -> dict:
    price      = market.get("xauusd", 0)
    volatility = market.get("volatility", 0)
    gold_bias  = sentiment.get("gold_bias", 0)
    raw_delta  = orderflow.get("raw_delta", 0)
    absorption = orderflow.get("absorption", False)

    trap_score = 0.0
    reasons    = []
    trap_type  = None

    if not price or not levels:
        return {"trap_score": 0.0, "reasons": [], "trap_type": None, "alert": False}

    resistance = levels.get("resistance", [])
    support    = levels.get("support", [])

    # ── 1. Near key resistance with bullish sentiment → bull trap risk ──
    for i, r in enumerate(resistance):
        dist_pct = abs(price - r) / price * 100 if r else 99
        if dist_pct < 0.4:
            weight = [0.20, 0.15, 0.10][i]
            trap_score += weight
            reasons.append(f"near_R{i+1}({r:.1f})")
            if gold_bias > 0:
                trap_score += 0.10
                reasons.append("bullish_at_resistance")
                trap_type = "bull_trap"
            break

    # ── 2. Near key support with bearish sentiment → bear trap risk ──
    for i, s in enumerate(support):
        dist_pct = abs(price - s) / price * 100 if s else 99
        if dist_pct < 0.4:
            weight = [0.20, 0.15, 0.10][i]
            trap_score += weight
            reasons.append(f"near_S{i+1}({s:.1f})")
            if gold_bias < 0:
                trap_score += 0.10
                reasons.append("bearish_at_support")
                trap_type = "bear_trap"
            break

    # ── 3. Divergence: price momentum vs news sentiment ──
    if raw_delta > 0.3 and gold_bias < -0.1:
        trap_score += 0.12
        reasons.append("flow_sentiment_divergence")

    # ── 4. Absorption: price stalls at extreme vol ──
    if absorption:
        trap_score += 0.08
        reasons.append("absorption_detected")

    # ── 5. Low volatility breakout → likely fake move ──
    if volatility < 0.2 and abs(raw_delta) > 0.5:
        trap_score += 0.10
        reasons.append("low_vol_breakout")

    trap_score = round(min(trap_score, 1.0), 3)
    alert = trap_score >= 0.30

    return {
        "trap_score": trap_score,
        "trap_type":  trap_type,
        "reasons":    reasons,
        "alert":      alert,
        "label": (
            "TRAP ALERT" if trap_score >= 0.5 else
            "Elevated Risk" if trap_score >= 0.3 else
            "Clear"
        ),
    }
