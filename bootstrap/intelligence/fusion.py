"""
Fusion Engine — The Unified Brain Decision Layer
Combines all agents into one weighted, coherent decision.
Weights: base_signal=35%, orderflow=25%, macro=20%, trap_penalty=20%
"""
from intelligence.memory import load_memory


def fuse(
    base_confidence: float,
    base_direction:  str,
    orderflow: dict,
    trap:      dict,
    macro:     dict,
    penalty:   float = 0.0,
) -> dict:
    mem = load_memory()
    w   = mem.get("weights", {"news": 0.30, "market": 0.30, "sentiment": 0.40})

    # Dynamic weight scaling from memory
    w_news = w.get("news", 0.30)
    w_mkt  = w.get("market", 0.30)
    w_sent = w.get("sentiment", 0.40)

    w_base = 0.30 + w_sent * 0.10
    w_of   = 0.25 + w_mkt  * 0.05
    w_mac  = 0.20 + w_news * 0.05
    w_trap = 0.20

    of_score  = orderflow.get("score", 0.5)
    mac_score = macro.get("macro_score", 0.5)
    trap_scr  = trap.get("trap_score", 0.0)

    # Fusion formula
    raw_conf = (
        w_base * base_confidence +
        w_of   * of_score +
        w_mac  * mac_score -
        w_trap * trap_scr -
        penalty
    )
    fusion_confidence = round(max(0.0, min(1.0, raw_conf)), 4)

    # Direction logic
    of_delta   = orderflow.get("delta", 0)
    mac_bias   = macro.get("bias", "neutral")
    trap_alert = trap.get("alert", False)

    direction_votes = {"BUY": 0, "SELL": 0, "WAIT": 0}

    # Base signal vote
    if base_direction in direction_votes:
        direction_votes[base_direction] += 2

    # OrderFlow vote
    if of_delta == 1:
        direction_votes["BUY"] += 1
    elif of_delta == -1:
        direction_votes["SELL"] += 1

    # Macro vote
    if mac_bias == "bullish":
        direction_votes["BUY"] += 1
    elif mac_bias == "bearish":
        direction_votes["SELL"] += 1

    # Trap veto: override to WAIT if trap alert is strong
    if trap_alert and trap_scr > 0.55:
        final_action = "WAIT"
    else:
        best = max(direction_votes, key=direction_votes.get)
        votes = direction_votes[best]
        # Signal if: all agents agree (4+ votes) even at moderate confidence
        # or strong confidence with simple majority
        if votes >= 4 and fusion_confidence >= 0.50:
            final_action = best
        elif votes >= 2 and fusion_confidence >= 0.58:
            final_action = best
        elif fusion_confidence >= 0.68:
            final_action = best
        else:
            final_action = "WAIT"
        if direction_votes.get(final_action, 0) == 0:
            final_action = "WAIT"

    # Reason chain
    reasons = [
        f"base_signal:{base_direction}({base_confidence:.2f})",
        f"orderflow:{orderflow.get('imbalance','?')}({of_score:.2f})",
        f"macro:{mac_bias}({mac_score:.2f})",
        f"trap:{trap.get('label','?')}({trap_scr:.2f})",
    ]
    if penalty > 0:
        reasons.append(f"penalty:{penalty:.2f}")
    if trap_alert:
        reasons.append("⚠ trap_veto_active")

    return {
        "action":           final_action,
        "confidence":       fusion_confidence,
        "direction":        final_action,
        "reasons":          reasons,
        "component_scores": {
            "base":      round(base_confidence, 3),
            "orderflow": round(of_score, 3),
            "macro":     round(mac_score, 3),
            "trap_penalty": round(trap_scr, 3),
        },
    }
