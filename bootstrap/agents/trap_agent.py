"""
Trap Agent — كاشف الأفخاخ المؤسسي المعزز.

يدمج:
  - إشارات الفخ الهيكلية (stop hunt, fake move, vacuum)
  - بيانات COT (تراكم المراكز = خطر انعكاس)
  - تضارب الماكرو مع الإشارة
  - الثقة العالية بدون محفز واضح
"""

from __future__ import annotations
from typing import Any


def run_trap(
    price: float,
    signal_dir: str,
    confidence: float,
    levels: dict,
    sentiment: dict,
    macro: dict | None = None,
    cot: dict | None = None,
    traps_raw: dict | None = None,
) -> dict:
    trap_score = 0.0
    reasons: list[str] = []
    severity = "NORMAL"

    # ── 1. أفخاخ هيكلية من trap_detector ─────────────────────────
    if traps_raw:
        base_score = traps_raw.get("score", 0)
        trap_score += base_score * 0.5
        for t in traps_raw.get("traps", []):
            reasons.append(t.get("type", "UNKNOWN"))

    # ── 2. COT: تراكم مراكز المضاربين = خطر انعكاس ───────────────
    if cot:
        tilt     = cot.get("speculator_tilt", "")
        strength = cot.get("speculator_tilt_strength", 0) or 0
        if tilt == "EXTREME_LONG" and signal_dir == "BUY":
            add = 0.30 * strength
            trap_score += add
            reasons.append(f"COT_CROWDED_LONG ({strength:.2f}) — reversal risk")
        elif tilt == "EXTREME_SHORT" and signal_dir == "SELL":
            add = 0.30 * strength
            trap_score += add
            reasons.append(f"COT_CROWDED_SHORT ({strength:.2f}) — reversal risk")

    # ── 3. ثقة عالية بدون محفز إخباري واضح ───────────────────────
    sent_label = (sentiment or {}).get("label", "neutral")
    if confidence > 0.90 and sent_label in (None, "neutral"):
        trap_score += 0.20
        reasons.append("HIGH_CONF_NO_NEWS_CATALYST")

    # ── 4. تضارب ماكرو حاد مع الإشارة ────────────────────────────
    if macro:
        dxy   = (macro.get("dxy_yahoo") or macro.get("dxy") or {}).get("change_pct", 0) or 0
        tnx   = (macro.get("yield_10y") or macro.get("tnx") or {}).get("change_pct", 0) or 0
        vix_v = (macro.get("vix") or {}).get("value") or 0

        if signal_dir == "BUY" and dxy > 0.010:
            trap_score += 0.15
            reasons.append(f"MACRO_CONTRADICTION: DXY rising ({dxy:.3f}) vs BUY signal")

        if signal_dir == "BUY" and tnx > 0.010:
            trap_score += 0.12
            reasons.append(f"MACRO_CONTRADICTION: 10Y yield rising ({tnx:.3f}) vs BUY")

        if vix_v >= 30 and signal_dir in ("BUY", "SELL"):
            trap_score += 0.18
            reasons.append(f"HIGH_VOLATILITY_REGIME: VIX={vix_v:.1f} — erratic moves")

    # ── 5. قرب من مقاومة/دعم شديد مع إشارة موجهة نحوها ─────────
    liq = (levels or {}).get("liquidity_zones", [])
    for z in liq:
        if z.get("strength") == "extreme":
            dp = z.get("distance_pct", 99)
            if signal_dir == "BUY" and 0 < dp < 0.3:
                trap_score += 0.12
                reasons.append(f"BUYING_INTO_EXTREME_RESISTANCE: {z['label']}")
                break
            elif signal_dir == "SELL" and -0.3 < dp < 0:
                trap_score += 0.12
                reasons.append(f"SELLING_INTO_EXTREME_SUPPORT: {z['label']}")
                break

    trap_score = min(round(trap_score, 4), 1.0)

    if trap_score >= 0.65:
        severity = "CRITICAL"
    elif trap_score >= 0.40:
        severity = "ELEVATED"
    elif trap_score >= 0.20:
        severity = "MODERATE"
    else:
        severity = "NORMAL"

    return {
        "trap_score": trap_score,
        "severity":   severity,
        "reasons":    reasons,
        "cot_risk":   bool(cot and cot.get("speculator_tilt", "").startswith("EXTREME")),
        "macro_conflict": any("MACRO_CONTRADICTION" in r for r in reasons),
    }
