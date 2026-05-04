"""
Mode Profiles — كل وضع = عقل مستقل بأوزان مختلفة.

LONG   → يهيمن الماكرو والـ COT (تفكير مؤسسي بطيء)
DAILY  → توازن بين الماكرو والتدفق (اليوم الواحد)
MID    → يهيمن التدفق والتوقيت (H4)
SCALP  → يهيمن التدفق + كشف الفخاخ (دقائق)
"""

MODES: dict[str, dict] = {
    "LONG": {
        "tf": "W1",
        "weights": {
            "base":       0.50,
            "macro":      0.30,
            "orderflow":  0.10,
            "trap":       0.10,
        },
        "min_conf":   0.75,
        "risk":       0.010,
        "atr_mult":   2.5,
        "rr_target":  2.5,
        "description": "Macro-driven swing — COT + DXY thesis",
    },
    "DAILY": {
        "tf": "D1",
        "weights": {
            "base":       0.40,
            "macro":      0.20,
            "orderflow":  0.25,
            "trap":       0.15,
        },
        "min_conf":   0.70,
        "risk":       0.010,
        "atr_mult":   1.8,
        "rr_target":  1.8,
        "description": "Balanced: structure + macro + flow",
    },
    "MID": {
        "tf": "H4",
        "weights": {
            "base":       0.35,
            "macro":      0.15,
            "orderflow":  0.30,
            "trap":       0.20,
        },
        "min_conf":   0.68,
        "risk":       0.008,
        "atr_mult":   1.3,
        "rr_target":  1.5,
        "description": "Flow-dominant — timing + entry precision",
    },
    "SCALP": {
        "tf": "H4_intensive",
        "weights": {
            "base":       0.25,
            "macro":      0.10,
            "orderflow":  0.40,
            "trap":       0.25,
        },
        "min_conf":   0.65,
        "risk":       0.005,
        "atr_mult":   1.0,
        "rr_target":  1.2,
        "description": "Speed + trap detection — tight SL, fast exit",
    },
}

VALID_MODES = set(MODES.keys())
