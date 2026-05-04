"""
Decision Fusion Engine — يدمج كل العقول في قرار واحد.

خطوات الدمج:
  1. إشارة أساسية (من pipeline الرئيسي)
  2. مخرجات وكلاء الأوضاع الأربعة
  3. مخرج AUTO (أفضل وضع)
  4. عقوبات الجودة (بيانات قديمة، تضارب)
  5. قرار نهائي + مستوى ثقة مدمج
"""

from __future__ import annotations
import time
from typing import Any

STALE_SEC = 30


def fuse(
    intel: dict,
    auto_result: dict,
    modes_breakdown: list[dict],
    penalty: float = 0.0,
) -> dict:
    signal    = intel.get("signal", {})
    base_conf = signal.get("confidence", 0.0)
    base_dir  = signal.get("direction", "WAIT")

    auto_conf = auto_result.get("score", 0.0)
    auto_dir  = auto_result.get("decision", "WAIT")

    # ── تحقق من اتفاق الإشارتين ──────────────────────────────────
    agree = (base_dir == auto_dir) and base_dir != "WAIT"
    if agree:
        fused_conf = 0.60 * base_conf + 0.40 * auto_conf
        conflict_penalty = 0.0
    elif base_dir != "WAIT" and auto_dir == "WAIT":
        fused_conf = 0.70 * base_conf + 0.30 * auto_conf
        conflict_penalty = 0.05
    elif base_dir == "WAIT":
        fused_conf = auto_conf * 0.85
        conflict_penalty = 0.0
    else:
        # تعارض صريح BUY vs SELL
        fused_conf = min(base_conf, auto_conf) * 0.50
        conflict_penalty = 0.25

    fused_conf = max(0.0, min(1.0, fused_conf - penalty - conflict_penalty))

    # ── القرار النهائي ────────────────────────────────────────────
    if fused_conf >= 0.68 and agree and base_dir != "WAIT":
        final_action = base_dir
    elif fused_conf >= 0.65 and auto_dir != "WAIT":
        final_action = auto_dir
    elif fused_conf >= 0.62 and base_dir != "WAIT":
        final_action = base_dir
    else:
        final_action = "WAIT"

    # ── إجماع الأوضاع الأربعة ────────────────────────────────────
    votes: dict[str, int] = {"BUY": 0, "SELL": 0, "WAIT": 0}
    for m in modes_breakdown:
        votes[m.get("decision", "WAIT")] = votes.get(m.get("decision", "WAIT"), 0) + 1

    # ── أسباب القرار ─────────────────────────────────────────────
    reasons = [
        f"base={base_dir}({base_conf:.2f})",
        f"auto={auto_dir}({auto_conf:.2f})",
        f"fused_conf={fused_conf:.2f}",
        f"votes=BUY:{votes['BUY']} SELL:{votes['SELL']} WAIT:{votes['WAIT']}",
    ]
    if conflict_penalty > 0:
        reasons.append(f"conflict_penalty={conflict_penalty:.2f}")
    if penalty > 0:
        reasons.append(f"quality_penalty={penalty:.2f}")

    # ── تصنيف مستوى الثقة ────────────────────────────────────────
    if fused_conf >= 0.85:
        tier = "INSTITUTIONAL"
    elif fused_conf >= 0.72:
        tier = "HIGH"
    elif fused_conf >= 0.58:
        tier = "MODERATE"
    else:
        tier = "LOW"

    return {
        "final_action":   final_action,
        "fused_conf":     round(fused_conf, 4),
        "confidence_tier": tier,
        "base_signal":    base_dir,
        "auto_mode":      auto_result.get("mode", "—"),
        "auto_dir":       auto_dir,
        "agreement":      agree,
        "conflict_penalty": round(conflict_penalty, 4),
        "quality_penalty": round(penalty, 4),
        "votes":          votes,
        "reasons":        reasons,
    }
