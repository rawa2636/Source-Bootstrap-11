"""
Macro Agent — محلل الماكرو الحقيقي.

يحلل:
  - DXY (علاقة عكسية قوية مع الذهب)
  - عوائد السندات 10 سنوات
  - VIX (مؤشر الخوف / الملاذ الآمن)
  - تغير ATR14 (نشاط السوق الحقيقي)

يُنتج:
  - macro_score ∈ [-1, 1] (إيجابي = صاعد للذهب)
  - bias: BULLISH / BEARISH / NEUTRAL
  - مكونات مفصلة لكل عامل
"""

from __future__ import annotations
from typing import Any


W_DXY    = 0.38
W_YIELDS = 0.28
W_VIX    = 0.22
W_ATR    = 0.12


def run_macro(macro: dict | None, cot: dict | None = None) -> dict:
    if not macro:
        return {
            "macro_score": 0.5,
            "bias": "NEUTRAL",
            "components": {"error": "no_macro_data"},
        }

    score = 0.0
    components: dict[str, Any] = {}

    # ── DXY (أقوى عامل — علاقة عكسية) ───────────────────────────
    dxy_block = macro.get("dxy_yahoo") or macro.get("dxy") or {}
    dxy_val   = dxy_block.get("value")
    dxy_chg   = dxy_block.get("change_pct", 0) or 0

    if dxy_val is not None:
        if dxy_chg < -0.005:
            dxy_contrib = min(1.0, abs(dxy_chg) * 40)
            score += W_DXY * dxy_contrib
            components["dxy"] = {"value": dxy_val, "signal": "BULLISH_GOLD", "strength": round(dxy_contrib, 3)}
        elif dxy_chg > 0.005:
            dxy_contrib = min(1.0, abs(dxy_chg) * 40)
            score -= W_DXY * dxy_contrib
            components["dxy"] = {"value": dxy_val, "signal": "BEARISH_GOLD", "strength": round(dxy_contrib, 3)}
        else:
            components["dxy"] = {"value": dxy_val, "signal": "NEUTRAL", "strength": 0}

    # ── عوائد السندات 10 سنوات (علاقة عكسية) ─────────────────────
    tnx_block = macro.get("yield_10y") or macro.get("tnx") or {}
    tnx_val   = tnx_block.get("value")
    tnx_chg   = tnx_block.get("change_pct", 0) or 0

    if tnx_val is not None:
        if tnx_chg < -0.005:
            y_contrib = min(1.0, abs(tnx_chg) * 30)
            score += W_YIELDS * y_contrib
            components["yields"] = {"value": tnx_val, "signal": "BULLISH_GOLD", "strength": round(y_contrib, 3)}
        elif tnx_chg > 0.005:
            y_contrib = min(1.0, abs(tnx_chg) * 30)
            score -= W_YIELDS * y_contrib
            components["yields"] = {"value": tnx_val, "signal": "BEARISH_GOLD", "strength": round(y_contrib, 3)}
        else:
            components["yields"] = {"value": tnx_val, "signal": "NEUTRAL", "strength": 0}

    # ── VIX (الخوف = ملاذ آمن = صعود الذهب) ────────────────────
    vix_block = macro.get("vix") or {}
    vix_val   = vix_block.get("value")
    vix_chg   = vix_block.get("change_pct", 0) or 0

    if vix_val is not None:
        if vix_val >= 25 or vix_chg > 0.10:
            v_contrib = min(1.0, max((vix_val - 20) / 15 if vix_val >= 25 else 0, vix_chg * 5))
            score += W_VIX * v_contrib
            components["vix"] = {"value": vix_val, "signal": "RISK_OFF_BULLISH_GOLD", "strength": round(v_contrib, 3)}
        elif vix_val <= 15:
            v_contrib = min(1.0, (15 - vix_val) / 8)
            score -= W_VIX * v_contrib
            components["vix"] = {"value": vix_val, "signal": "RISK_ON_BEARISH_GOLD", "strength": round(v_contrib, 3)}
        else:
            components["vix"] = {"value": vix_val, "signal": "NEUTRAL", "strength": 0}

    # ── ATR (نشاط السوق) ──────────────────────────────────────────
    gold_block = macro.get("gold_ohlc") or macro.get("gold") or {}
    atr_pct    = gold_block.get("atr14_pct")
    if atr_pct is not None:
        if atr_pct > 0.025:
            score += W_ATR * 0.5
            components["atr"] = {"pct": atr_pct, "signal": "HIGH_ACTIVITY"}
        else:
            components["atr"] = {"pct": atr_pct, "signal": "NORMAL"}

    # ── COT overlay ─────────────────────────────────────────────
    if cot:
        tilt = cot.get("speculator_tilt", "")
        strength = cot.get("speculator_tilt_strength", 0) or 0
        if tilt == "EXTREME_LONG":
            score -= 0.08 * strength
            components["cot_overlay"] = f"CAUTION: extreme_long crowding (score -{0.08*strength:.3f})"
        elif tilt == "EXTREME_SHORT":
            score += 0.08 * strength
            components["cot_overlay"] = f"CONTRARIAN: extreme_short possible squeeze (score +{0.08*strength:.3f})"

    score = max(-1.0, min(1.0, score))
    macro_score_0_1 = (score + 1) / 2

    if score > 0.20:
        bias = "BULLISH"
    elif score < -0.20:
        bias = "BEARISH"
    else:
        bias = "NEUTRAL"

    return {
        "macro_score":   round(macro_score_0_1, 4),
        "raw_score":     round(score, 4),
        "bias":          bias,
        "components":    components,
        "dominant_factor": _dominant(components),
    }


def _dominant(components: dict) -> str:
    strengths = {}
    for k, v in components.items():
        if isinstance(v, dict) and "strength" in v:
            strengths[k] = v["strength"]
    if not strengths:
        return "none"
    return max(strengths, key=lambda x: strengths[x])
