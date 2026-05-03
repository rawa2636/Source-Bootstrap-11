"""
Trading Modes — LONG / DAILY / MID / SCALP.

Each mode bundles together:
  * timeframe label  (W1 / D1 / H4)
  * atr_mult         — multiplier on the daily ATR for SL sizing
  * rr_target        — target reward:risk for TP1
  * update_interval  — refresh seconds (UI/scheduler hint)
  * ui_focus         — which panels matter most for this style

Mode is persisted in `data/mode_state.json` via `atomic_json`.
"""

import os
import sys
from typing import Optional

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from atomic_json import read_json, write_json  # noqa: E402

_BASE = os.path.dirname(os.path.dirname(__file__))
STATE_FILE = os.path.join(_BASE, "data", "mode_state.json")

MODES = {
    "LONG": {
        "timeframe": "W1",
        "atr_mult": 2.5,
        "rr_target": 2.5,
        "update_interval_sec": 600,
        "ui_focus": ["cot", "macro", "bias"],
        "hide": ["intraday_ticks"],
        "description": "Position / swing — wide SL, far TP, macro-driven view",
    },
    "DAILY": {
        "timeframe": "D1",
        "atr_mult": 1.8,
        "rr_target": 1.8,
        "update_interval_sec": 300,
        "ui_focus": ["zones", "atr", "news", "timing"],
        "hide": [],
        "description": "Intraday over 1–2 days — balanced macro and structure",
    },
    "MID": {
        "timeframe": "H4",
        "atr_mult": 1.3,
        "rr_target": 1.5,
        "update_interval_sec": 180,
        "ui_focus": ["timing", "signal", "entry_tp"],
        "hide": ["macro_deep"],
        "description": "Hours to a day — execution focused",
    },
    "SCALP": {
        "timeframe": "H4_intensive",
        "atr_mult": 1.0,
        "rr_target": 1.2,
        "update_interval_sec": 60,
        "ui_focus": ["timing", "signal"],
        "hide": ["macro_deep", "news_panel", "cot"],
        "description": "Minutes to hours — tight SL, fast exits",
    },
}

VALID_MODES = set(MODES.keys())
DEFAULT_MODE = "DAILY"


def get_mode_config(mode: Optional[str] = None) -> dict:
    if mode and mode in MODES:
        return {"name": mode, **MODES[mode]}
    state = read_json(STATE_FILE, default={})
    name = state.get("mode") if isinstance(state, dict) else None
    if name not in MODES:
        name = DEFAULT_MODE
    return {"name": name, **MODES[name]}


def set_mode(mode: str) -> dict:
    if mode not in VALID_MODES:
        raise ValueError(f"mode must be one of {sorted(VALID_MODES)}")
    write_json(STATE_FILE, {"mode": mode})
    return get_mode_config(mode)


def list_modes() -> dict:
    return {
        "available": [{"name": k, **v} for k, v in MODES.items()],
        "active": get_mode_config(),
    }


def auto_suggest(macro: dict | None, cot: dict | None, market: dict | None) -> dict:
    reasons = []
    chosen = DEFAULT_MODE

    vix = (macro or {}).get("vix") or {}
    gold_block = (macro or {}).get("gold_ohlc") or {}
    atr_pct = gold_block.get("atr14_pct")
    vix_value = vix.get("value")
    cot_tilt = (cot or {}).get("speculator_tilt")

    if vix_value is not None and vix_value >= 25:
        chosen = "SCALP"
        reasons.append(f"VIX={vix_value} ≥ 25 — high-vol regime, scalp only")
    elif atr_pct is not None and atr_pct >= 0.025:
        chosen = "MID"
        reasons.append(f"ATR14%={atr_pct:.4f} ≥ 2.5% — wide intraday ranges")
    elif cot_tilt in ("EXTREME_LONG", "EXTREME_SHORT"):
        chosen = "LONG"
        reasons.append(f"COT tilt={cot_tilt} — positioning extreme, swing setup")
    else:
        reasons.append("No regime trigger — default DAILY")

    return {
        "suggested": chosen,
        "config": {"name": chosen, **MODES[chosen]},
        "reasoning": reasons,
        "inputs_used": {
            "vix": vix_value,
            "atr14_pct": atr_pct,
            "cot_tilt": cot_tilt,
        },
    }
