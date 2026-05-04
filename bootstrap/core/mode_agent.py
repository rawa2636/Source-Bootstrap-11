"""
Mode Agent — كل زر يُحلّل بمنطقه الخاص.

apply_mode(mode, base_conf, signal_dir, agents) → تقرير وضع واحد.
auto_select(results) → يختار الأفضل (أو WAIT إن لم يتجاوز أحد الحد).

المبدأ: جميع الأوضاع تمر بنفس الـ Pipeline؛
        الفرق فقط في الأوزان وحد الثقة الدنيا.
"""

from __future__ import annotations
from core.mode_profiles import MODES, VALID_MODES


def apply_mode(
    mode: str,
    signal_dir: str,
    base_conf: float,
    agents: dict,
) -> dict:
    if mode not in MODES:
        mode = "DAILY"
    cfg = MODES[mode]
    w   = cfg["weights"]

    of_score    = agents.get("orderflow", {}).get("score", 0.5)
    macro_score = agents.get("macro",     {}).get("macro_score", 0.5)
    trap_score  = agents.get("trap",      {}).get("trap_score", 0.0)

    raw = (
        w["base"]      * base_conf  +
        w["orderflow"] * of_score   +
        w["macro"]     * macro_score -
        w["trap"]      * trap_score
    )
    score = max(0.0, min(1.0, raw))

    if score >= cfg["min_conf"] and signal_dir in ("BUY", "SELL"):
        decision = signal_dir
    else:
        decision = "WAIT"

    return {
        "mode":     mode,
        "score":    round(score, 4),
        "decision": decision,
        "risk":     cfg["risk"],
        "min_conf": cfg["min_conf"],
        "reached":  score >= cfg["min_conf"],
        "tf":       cfg["tf"],
        "weights":  w,
    }


def run_all_modes(signal_dir: str, base_conf: float, agents: dict) -> list[dict]:
    return [
        apply_mode(m, signal_dir, base_conf, agents)
        for m in ("LONG", "DAILY", "MID", "SCALP")
    ]


def auto_select(results: list[dict]) -> dict:
    THRESHOLD = 0.65
    eligible  = [r for r in results if r["reached"] and r["score"] >= THRESHOLD]

    if not eligible:
        best = max(results, key=lambda x: x["score"])
        return {
            **best,
            "decision":        "WAIT",
            "auto_reason":     f"No mode cleared threshold {THRESHOLD} — best={best['mode']} score={best['score']}",
            "consensus_count": 0,
        }

    # إذا تعددت الأوضاع — اختر الذي يحمل أعلى درجة
    best = max(eligible, key=lambda x: x["score"])

    # تحقق من إجماع الاتجاه
    buy_count  = sum(1 for r in results if r["decision"] == "BUY")
    sell_count = sum(1 for r in results if r["decision"] == "SELL")
    consensus  = max(buy_count, sell_count)

    return {
        **best,
        "auto_reason":     f"Best brain: {best['mode']} (score={best['score']}) · consensus={consensus}/4",
        "consensus_count": consensus,
        "buy_votes":       buy_count,
        "sell_votes":      sell_count,
        "modes_breakdown": results,
    }
