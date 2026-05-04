"""
OrderFlow Agent — حساب تدفق الأوامر بدون بيانات عمق حقيقية.

يستخدم بروكسي ذكي مبني على:
  - زخم السعر وسرعة التغيير
  - نسبة السعر إلى مستويات الدعم/المقاومة
  - التطابق مع إشارة الإشارة الرئيسية
  - تمدد ATR كمؤشر على الاهتمام المؤسسي
"""

from __future__ import annotations
from typing import Any


def run_orderflow(
    price: float,
    signal_dir: str,
    confidence: float,
    levels: dict,
    market: dict,
    macro: dict | None = None,
) -> dict:
    score = 0.0
    components: dict[str, Any] = {}

    # ── 1. حجم الزخم الأساسي ──────────────────────────────────────
    momentum = market.get("momentum_pct") or 0.0
    atr_pct  = market.get("atr_pct")  or 0.0
    vol      = market.get("volatility") or 0.0

    if signal_dir == "BUY":
        delta = 1
        if momentum > 0.001:
            components["momentum"] = "buyers_pushing"
            score += 0.20
        elif momentum < -0.001:
            components["momentum"] = "sellers_absorbing"
            score -= 0.10
        else:
            components["momentum"] = "neutral"
    elif signal_dir == "SELL":
        delta = -1
        if momentum < -0.001:
            components["momentum"] = "sellers_pushing"
            score += 0.20
        elif momentum > 0.001:
            components["momentum"] = "buyers_absorbing"
            score -= 0.10
        else:
            components["momentum"] = "neutral"
    else:
        delta = 0

    # ── 2. نشاط السوق عبر ATR ─────────────────────────────────────
    if atr_pct > 0.025:
        components["vol_expansion"] = True
        score += 0.15
    elif atr_pct > 0.015:
        components["vol_expansion"] = False
        score += 0.08

    # ── 3. قرب من مناطق السيولة ───────────────────────────────────
    liq = levels.get("liquidity_zones", [])
    near_extreme = [z for z in liq if z.get("strength") == "extreme" and abs(z.get("distance_pct", 99)) < 0.5]
    if near_extreme:
        components["near_liquidity"] = [z["label"] for z in near_extreme]
        if signal_dir in ("BUY", "SELL"):
            score += 0.12

    # ── 4. تأكيد الثقة الأساسية ───────────────────────────────────
    if confidence > 0.85:
        score += 0.15
        components["high_conf_support"] = True
    elif confidence > 0.70:
        score += 0.08

    # ── 5. تدفق DXY ───────────────────────────────────────────────
    dxy_block = (macro or {}).get("dxy_yahoo") or (macro or {}).get("dxy") or {}
    dxy_chg   = dxy_block.get("change_pct", 0) or 0
    if signal_dir == "BUY" and dxy_chg < -0.005:
        score += 0.10
        components["dxy_flow"] = "usd_outflow_gold_bid"
    elif signal_dir == "SELL" and dxy_chg > 0.005:
        score += 0.10
        components["dxy_flow"] = "usd_inflow_gold_ask"

    score = max(0.0, min(1.0, score))

    if delta > 0:
        imbalance = "buyers" if score > 0.5 else "neutral"
    elif delta < 0:
        imbalance = "sellers" if score > 0.5 else "neutral"
    else:
        imbalance = "neutral"

    return {
        "delta":      delta,
        "imbalance":  imbalance,
        "score":      round(score, 4),
        "absorption": near_extreme != [],
        "components": components,
    }
