"""
Risk Manager
Computes position size and enforces daily drawdown limits.
State is in-memory (resets on server restart — suitable for paper trading).
"""
import time

BASE_RISK           = 0.01   # 1% per trade
DAILY_DRAWDOWN_LIMIT = 0.03  # 3% max daily drawdown
MAX_TRADES_PER_DAY  = 8

_state = {
    "drawdown_today":  0.0,
    "trades_today":    0,
    "day_start":       time.time(),
    "equity_start":    1.0,
}


def _reset_if_new_day():
    now = time.time()
    elapsed = now - _state["day_start"]
    if elapsed > 86400:
        _state["drawdown_today"] = 0.0
        _state["trades_today"]   = 0
        _state["day_start"]      = now


def compute_risk(confidence: float, trap_score: float) -> dict:
    _reset_if_new_day()

    # Daily limits
    if _state["drawdown_today"] >= DAILY_DRAWDOWN_LIMIT:
        return {
            "allow":         False,
            "position_size": 0.0,
            "risk_pct":      0.0,
            "reason":        "daily_drawdown_limit_reached",
            "drawdown_today": round(_state["drawdown_today"] * 100, 2),
            "trades_today":  _state["trades_today"],
        }

    if _state["trades_today"] >= MAX_TRADES_PER_DAY:
        return {
            "allow":         False,
            "position_size": 0.0,
            "risk_pct":      0.0,
            "reason":        "max_trades_reached",
            "drawdown_today": round(_state["drawdown_today"] * 100, 2),
            "trades_today":  _state["trades_today"],
        }

    # Scale by confidence, penalize trap
    size = BASE_RISK * confidence * (1.0 - trap_score * 0.8)
    size = round(max(0.0, min(size, BASE_RISK)), 5)

    return {
        "allow":         True,
        "position_size": size,
        "risk_pct":      round(size * 100, 3),
        "reason":        "approved",
        "drawdown_today": round(_state["drawdown_today"] * 100, 2),
        "trades_today":  _state["trades_today"],
    }


def record_trade(pnl_pct: float):
    """Call after each simulated execution to track drawdown."""
    _reset_if_new_day()
    _state["trades_today"] += 1
    if pnl_pct < 0:
        _state["drawdown_today"] += abs(pnl_pct)
