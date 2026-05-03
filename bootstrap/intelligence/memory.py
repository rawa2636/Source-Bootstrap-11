"""
Self-learning memory store for predictor weights.

Hardened with input validation so bad `/feedback` payloads cannot
silently corrupt the weights, and now persisted via the shared
`atomic_json` helper for crash- and concurrency-safety.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from atomic_json import read_json, write_json  # noqa: E402

_BASE = os.path.dirname(os.path.dirname(__file__))
FILE = os.path.join(_BASE, "data", "memory.json")

VALID_LABELS = {"BUY", "SELL", "WAIT"}

_DEFAULT_WEIGHTS = {
    "news": 0.3,
    "market": 0.3,
    "sentiment": 0.4,
}


def load_memory() -> dict:
    data = read_json(FILE, default=None)
    if not isinstance(data, dict):
        return {"weights": dict(_DEFAULT_WEIGHTS), "total_predictions": 0, "correct": 0}
    if "weights" not in data or not isinstance(data["weights"], dict):
        data["weights"] = dict(_DEFAULT_WEIGHTS)
    return data


def save_memory(mem: dict) -> None:
    write_json(FILE, mem, indent=2)


def update_memory(prediction: str, actual: str) -> dict:
    if prediction not in VALID_LABELS or actual not in VALID_LABELS:
        raise ValueError(
            f"prediction and actual must be one of {sorted(VALID_LABELS)}"
        )

    mem = load_memory()
    correct = prediction == actual

    mem["total_predictions"] = mem.get("total_predictions", 0) + 1
    if correct:
        mem["correct"] = mem.get("correct", 0) + 1
    mem["last_correct"] = correct

    w = mem["weights"]
    if correct:
        w["news"] = round(min(w.get("news", 0) + 0.02, 0.6), 4)
        w["sentiment"] = round(min(w.get("sentiment", 0) + 0.02, 0.6), 4)
    else:
        w["market"] = round(min(w.get("market", 0) + 0.02, 0.6), 4)

    total = sum(w.values())
    if total > 0:
        for k in w:
            w[k] = round(w[k] / total, 4)

    mem["weights"] = w
    save_memory(mem)
    return mem


def get_accuracy() -> float:
    mem = load_memory()
    total = mem.get("total_predictions", 0)
    correct = mem.get("correct", 0)
    return round(correct / total, 4) if total > 0 else 0.0
