"""
Liquidity Trap & Hidden Liquidity Detector
Identifies three dangerous market structures:
  1. Stop Hunting Zones  — price within striking range of clustered stops
  2. Fake Move Signals   — high volatility with contradicting sentiment
  3. Liquidity Vacuum    — price suspended far from all key levels
"""

_STOP_HUNT_THRESH  = 0.12
_FAKE_MOVE_THRESH  = 0.08
_VACUUM_THRESH     = 0.40


def detect_traps(price: float, levels: dict, market: dict, sentiment: dict, signal: dict) -> dict:
    traps   = []
    alerts  = []
    score   = 0.0

    vol       = market.get("volatility", 0)
    direction = signal.get("direction", "WAIT")
    sent_label = sentiment.get("label", "neutral")

    resistance = levels.get("resistance", [])
    support    = levels.get("support", [])
    pivot      = levels.get("pivot", price)
    fibs       = list(levels.get("fibonacci", {}).values())
    psych      = levels.get("psych_levels", [])

    all_levels = resistance + support + [pivot] + fibs + psych

    extreme_levels = []
    for z in levels.get("liquidity_zones", []):
        if z["strength"] in ("extreme", "high"):
            extreme_levels.append(z)

    for z in extreme_levels:
        dist_pct = abs(z["distance_pct"])
        if dist_pct < _STOP_HUNT_THRESH:
            label = z["label"]
            side  = z["side"]
            traps.append({
                "type":     "STOP_HUNT",
                "severity": "HIGH" if dist_pct < 0.06 else "MEDIUM",
                "level":    z["level"],
                "label":    label,
                "distance": f"{dist_pct:.3f}%",
                "message":  f"Price {dist_pct:.2f}% from {label} — stop cluster zone active",
            })
            score += 0.35 if dist_pct < 0.06 else 0.20
            alerts.append(f"⚠ Stop hunt zone near {label} ({dist_pct:.2f}% away)")

    if vol > _FAKE_MOVE_THRESH:
        contradicts = (
            (direction == "BUY"  and sent_label == "bearish") or
            (direction == "SELL" and sent_label == "bullish")
        )
        if contradicts:
            traps.append({
                "type":     "FAKE_MOVE",
                "severity": "HIGH",
                "level":    None,
                "label":    "Signal vs News Contradiction",
                "distance": None,
                "message":  (
                    f"Signal says {direction} but news is {sent_label} "
                    f"with vol={vol:.3f} — possible engineered move"
                ),
            })
            score += 0.40
            alerts.append(f"⚠ Fake move risk — {direction} signal contradicts {sent_label} news")

        elif vol > _FAKE_MOVE_THRESH * 1.5:
            traps.append({
                "type":     "VOLATILITY_SPIKE",
                "severity": "MEDIUM",
                "level":    None,
                "label":    "Volatility Spike",
                "distance": None,
                "message":  f"Unusual volatility expansion ({vol:.3f}) — exercise caution",
            })
            score += 0.20
            alerts.append(f"⚠ Volatility spike detected ({vol:.3f})")

    if all_levels and price > 0:
        min_dist = min(abs(lv - price) / price * 100 for lv in all_levels if lv)
        if min_dist > _VACUUM_THRESH:
            traps.append({
                "type":     "LIQUIDITY_VACUUM",
                "severity": "MEDIUM",
                "level":    None,
                "label":    "Liquidity Vacuum",
                "distance": f"{min_dist:.2f}%",
                "message":  (
                    f"Price is {min_dist:.2f}% from nearest structure — "
                    "thin liquidity, moves can be exaggerated"
                ),
            })
            score += 0.25
            alerts.append(f"⚠ Liquidity vacuum — nearest level is {min_dist:.2f}% away")

    if price > 0:
        pivot_dist_pct = abs(pivot - price) / price * 100
        if pivot_dist_pct < 0.05:
            traps.append({
                "type":     "PIVOT_MAGNET",
                "severity": "LOW",
                "level":    pivot,
                "label":    "Pivot Magnet",
                "distance": f"{pivot_dist_pct:.3f}%",
                "message":  "Price magnetically attached to pivot — indecision zone",
            })
            score += 0.10
            alerts.append("⚠ Pivot magnet — price at PP, direction unconfirmed")

    score = min(round(score, 4), 1.0)

    if score > 0.6:
        danger = "CRITICAL"
    elif score > 0.35:
        danger = "ELEVATED"
    elif score > 0.15:
        danger = "MODERATE"
    else:
        danger = "NORMAL"

    return {
        "danger":  danger,
        "score":   score,
        "traps":   traps,
        "alerts":  alerts,
        "summary": _summarize(danger, traps),
    }


def _summarize(danger: str, traps: list) -> str:
    if not traps:
        return "No structural traps detected — clean flow"
    types = [t["type"] for t in traps]
    if "FAKE_MOVE" in types and "STOP_HUNT" in types:
        return "Double trap active — stop hunt + possible engineered move"
    if "FAKE_MOVE" in types:
        return "Potential engineered move — signal may be a trap"
    if "STOP_HUNT" in types:
        return "Stop cluster zone active — institutional sweep likely"
    if "LIQUIDITY_VACUUM" in types:
        return "Thin liquidity — price can snap violently"
    if "PIVOT_MAGNET" in types:
        return "Pivot indecision — wait for clear break"
    return f"{len(traps)} structural warning(s) detected"
