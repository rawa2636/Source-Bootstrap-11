"""
Execution Engine — محاكاة التنفيذ المؤسسي.

يحسب:
  - سعر الدخول الفعلي (مع spread)
  - حجم SL المبني على ATR
  - مستويات TP المتعددة
  - نسبة المخاطرة/المكافأة الحقيقية
"""

from __future__ import annotations
from typing import Any

SPREAD_PIPS = 0.30


def execute(
    action: str,
    risk: dict,
    price: float,
    signal: dict,
    mode_cfg: dict | None = None,
) -> dict:
    if not risk.get("allow") or action == "WAIT" or price <= 0:
        return {
            "status":      "NO_TRADE",
            "reason":      risk.get("reason", "action=WAIT or no price"),
            "action":      action,
            "entry":       None,
            "stop_loss":   None,
            "take_profits": [],
            "position_size": 0.0,
        }

    spread     = SPREAD_PIPS
    atr_mult   = (mode_cfg or {}).get("atr_mult",  1.8)
    rr_target  = (mode_cfg or {}).get("rr_target", 1.8)

    # سعر الدخول مع spread
    if action == "BUY":
        entry = round(price + spread * 0.5, 2)
    else:
        entry = round(price - spread * 0.5, 2)

    # استخدم SL/TP من الإشارة الأساسية إن توفرت
    base_sl  = signal.get("stop_loss")
    base_tp1 = (signal.get("take_profit") or [None])[0]
    base_atr = (signal.get("atr_estimate") or signal.get("atr") or price * 0.012)

    sl_distance  = abs(entry - base_sl)  if base_sl  else atr_mult * base_atr * 0.55
    tp1_distance = abs(entry - base_tp1) if base_tp1 else sl_distance * rr_target

    if action == "BUY":
        stop_loss   = round(entry - sl_distance,  2)
        tp1         = round(entry + tp1_distance, 2)
        tp2         = round(entry + tp1_distance * 1.618, 2)
        tp3         = round(entry + tp1_distance * 2.618, 2)
    else:
        stop_loss   = round(entry + sl_distance,  2)
        tp1         = round(entry - tp1_distance, 2)
        tp2         = round(entry - tp1_distance * 1.618, 2)
        tp3         = round(entry - tp1_distance * 2.618, 2)

    rr = round(tp1_distance / sl_distance, 2) if sl_distance > 0 else 0

    return {
        "status":       "EXECUTED",
        "action":       action,
        "entry":        entry,
        "stop_loss":    stop_loss,
        "take_profits": [tp1, tp2, tp3],
        "sl_distance":  round(sl_distance, 2),
        "rr_1":         rr,
        "position_size": risk.get("position_size", 0),
        "spread_applied": spread,
        "mode_atr_mult": atr_mult,
        "mode_rr_target": rr_target,
    }
