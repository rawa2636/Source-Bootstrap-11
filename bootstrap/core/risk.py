"""
Risk Manager — مدير المخاطر المؤسسي.

يحسب:
  - حجم المركز المناسب
  - حد الخسارة اليومية
  - حجم ATR-based للـ SL
  - رفض الصفقة إذا تجاوزنا الحد اليومي
"""

from __future__ import annotations
import time
import threading
from typing import Any

BASE_RISK            = 0.010
DAILY_DRAWDOWN_LIMIT = 0.030
MAX_POSITION         = 0.020

_lock = threading.Lock()
_state: dict[str, Any] = {
    "drawdown_today": 0.0,
    "trade_count_today": 0,
    "last_reset_day": None,
    "history": [],
}


def _reset_if_new_day() -> None:
    today = time.strftime("%Y-%m-%d")
    with _lock:
        if _state["last_reset_day"] != today:
            _state["drawdown_today"]   = 0.0
            _state["trade_count_today"] = 0
            _state["last_reset_day"]   = today


def record_trade_result(r_multiple: float) -> None:
    _reset_if_new_day()
    with _lock:
        if r_multiple < 0:
            _state["drawdown_today"] += abs(r_multiple) * BASE_RISK
        _state["trade_count_today"] += 1
        _state["history"].append({
            "ts": time.time(),
            "r":  round(r_multiple, 4),
        })
        if len(_state["history"]) > 200:
            _state["history"] = _state["history"][-200:]


def compute_risk(
    confidence: float,
    trap_score: float,
    fused_conf: float = 0.0,
) -> dict:
    _reset_if_new_day()

    with _lock:
        dd_today    = _state["drawdown_today"]
        trade_count = _state["trade_count_today"]

    if dd_today >= DAILY_DRAWDOWN_LIMIT:
        return {
            "allow":         False,
            "position_size": 0.0,
            "reason":        f"DAILY_LIMIT_HIT: drawdown={dd_today:.3f} >= {DAILY_DRAWDOWN_LIMIT}",
            "drawdown_today": round(dd_today, 4),
        }

    if trade_count >= 10:
        return {
            "allow":         False,
            "position_size": 0.0,
            "reason":        "MAX_TRADES_TODAY: 10 trades reached",
            "drawdown_today": round(dd_today, 4),
        }

    # حجم المركز: BASE × confidence × (1 - trap) × fused_boost
    fused_mult = 1.0 + (fused_conf - 0.65) * 0.5 if fused_conf > 0.65 else 1.0
    size = BASE_RISK * confidence * (1.0 - trap_score * 0.5) * fused_mult
    size = max(0.0, min(size, MAX_POSITION))

    remaining_headroom = DAILY_DRAWDOWN_LIMIT - dd_today
    size = min(size, remaining_headroom)

    return {
        "allow":            True,
        "position_size":    round(size, 5),
        "base_risk":        BASE_RISK,
        "confidence_mult":  round(confidence, 4),
        "trap_penalty":     round(trap_score * 0.5, 4),
        "fused_mult":       round(fused_mult, 4),
        "drawdown_today":   round(dd_today, 4),
        "remaining_budget": round(remaining_headroom, 4),
        "trades_today":     trade_count,
        "reason":           "OK",
    }


def get_state() -> dict:
    _reset_if_new_day()
    with _lock:
        return {
            "drawdown_today":    round(_state["drawdown_today"], 4),
            "trade_count_today": _state["trade_count_today"],
            "daily_limit":       DAILY_DRAWDOWN_LIMIT,
            "utilization_pct":   round(_state["drawdown_today"] / DAILY_DRAWDOWN_LIMIT * 100, 1),
            "last_reset_day":    _state["last_reset_day"],
        }
