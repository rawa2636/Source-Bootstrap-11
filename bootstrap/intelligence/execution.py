"""
Execution Layer (Simulation)
Computes smart entry, SL and multi-level TP using actual level data.
When real execution is wired, replace the return dict's `status` logic.
"""


def compute_levels_execution(action: str, price: float, levels: dict) -> dict:
    """Build TP/SL from actual Pivot/Support/Resistance levels."""
    support    = levels.get("support",    [])
    resistance = levels.get("resistance", [])
    pivot      = levels.get("pivot",      price)

    daily_range = levels.get("daily_range_est", price * 0.008)

    if action == "BUY":
        sl   = support[0] if support else round(price - daily_range * 0.55, 2)
        tp1  = resistance[0] if resistance else round(price + daily_range * 0.80, 2)
        tp2  = resistance[1] if len(resistance) > 1 else round(price + daily_range * 1.60, 2)
        tp3  = resistance[2] if len(resistance) > 2 else round(price + daily_range * 2.50, 2)

    elif action == "SELL":
        sl   = resistance[0] if resistance else round(price + daily_range * 0.55, 2)
        tp1  = support[0] if support else round(price - daily_range * 0.80, 2)
        tp2  = support[1] if len(support) > 1 else round(price - daily_range * 1.60, 2)
        tp3  = support[2] if len(support) > 2 else round(price - daily_range * 2.50, 2)

    else:
        return {
            "status":     "NO_TRADE",
            "reason":     "WAIT signal or risk block",
            "entry":      None,
            "stop_loss":  None,
            "take_profit": [],
            "risk_reward": None,
        }

    risk   = abs(price - sl) if sl else daily_range * 0.55
    reward = abs(tp1 - price) if tp1 else daily_range * 0.80
    rr     = round(reward / risk, 2) if risk > 0 else None

    return {
        "status":      "READY",
        "entry":       round(price, 2),
        "stop_loss":   round(sl, 2) if sl else None,
        "take_profit": [
            round(tp1, 2) if tp1 else None,
            round(tp2, 2) if tp2 else None,
            round(tp3, 2) if tp3 else None,
        ],
        "risk_reward": rr,
        "pivot":       round(pivot, 2),
    }


def simulate_execution(action: str, risk: dict, price: float, levels: dict) -> dict:
    levels_exec = compute_levels_execution(action, price, levels)

    if not risk.get("allow") or action == "WAIT":
        levels_exec["status"] = "NO_TRADE"
        levels_exec["reason"] = risk.get("reason", "WAIT")
        return levels_exec

    levels_exec["position_size"] = risk.get("position_size", 0)
    levels_exec["risk_pct"]      = risk.get("risk_pct", 0)
    return levels_exec
