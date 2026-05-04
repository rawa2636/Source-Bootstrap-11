"""
Performance Memory — ذاكرة أداء كل وكيل (وضع).

تتبع دقة كل وضع بشكل مستقل:
  - LONG / DAILY / MID / SCALP
  - إجمالي القرارات، الصحيحة، الخاطئة
  - دقة متحركة (نافذة 50 آخر قرار)
  - يُستخدم لضبط الأوزان تكيفياً
"""

from __future__ import annotations
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from atomic_json import read_json, write_json  # noqa: E402

_BASE = os.path.dirname(os.path.dirname(__file__))
PERF_FILE = os.path.join(_BASE, "data", "performance_memory.json")

WINDOW = 50
VALID_MODES = {"LONG", "DAILY", "MID", "SCALP", "AUTO"}
VALID_OUTCOMES = {"correct", "incorrect", "partial"}

_EMPTY_RECORD: dict = {
    "total":   0,
    "correct": 0,
    "incorrect": 0,
    "partial": 0,
    "accuracy": 0.0,
    "recent": [],
}


def _load() -> dict:
    raw = read_json(PERF_FILE, default={})
    return raw if isinstance(raw, dict) else {}


def _save(data: dict) -> None:
    write_json(PERF_FILE, data)


def record(mode: str, decision: str, outcome: str) -> dict:
    if mode not in VALID_MODES:
        return {"error": f"invalid mode {mode}"}
    if outcome not in VALID_OUTCOMES:
        return {"error": f"invalid outcome {outcome}"}

    data  = _load()
    rec   = data.get(mode, dict(_EMPTY_RECORD))
    rec   = dict(rec)
    rec.setdefault("recent", [])

    rec["total"]   += 1
    rec[outcome]   += 1

    entry = {"ts": time.time(), "decision": decision, "outcome": outcome}
    rec["recent"].append(entry)
    if len(rec["recent"]) > WINDOW:
        rec["recent"] = rec["recent"][-WINDOW:]

    decided = rec["correct"] + rec["incorrect"]
    rec["accuracy"] = round(rec["correct"] / decided, 4) if decided > 0 else 0.0

    data[mode] = rec
    _save(data)
    return {"mode": mode, "accuracy": rec["accuracy"], "total": rec["total"]}


def get_performance(mode: str | None = None) -> dict:
    data = _load()
    if mode:
        return data.get(mode, dict(_EMPTY_RECORD))
    return {
        m: data.get(m, dict(_EMPTY_RECORD))
        for m in ("LONG", "DAILY", "MID", "SCALP", "AUTO")
    }


def get_accuracy(mode: str) -> float:
    rec = get_performance(mode)
    return rec.get("accuracy", 0.0)


def adaptive_weights(base_weights: dict) -> dict:
    data = _load()
    result = {}
    for mode, w in base_weights.items():
        acc = (data.get(mode, {}).get("accuracy", 0.5)) or 0.5
        result[mode] = round(w * (0.5 + acc), 4)
    total = sum(result.values()) or 1
    return {k: round(v / total, 4) for k, v in result.items()}
