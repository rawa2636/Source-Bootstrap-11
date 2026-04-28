import json
import os

_BASE = os.path.dirname(os.path.dirname(__file__))
FILE = os.path.join(_BASE, "data", "memory.json")

_DEFAULT_WEIGHTS = {
    "news": 0.3,
    "market": 0.3,
    "sentiment": 0.4,
}


def load_memory() -> dict:
    if not os.path.exists(FILE):
        return {"weights": dict(_DEFAULT_WEIGHTS), "total_predictions": 0, "correct": 0}
    with open(FILE) as f:
        return json.load(f)


def save_memory(mem: dict) -> None:
    os.makedirs(os.path.dirname(FILE), exist_ok=True)
    with open(FILE, "w") as f:
        json.dump(mem, f, indent=2)


def update_memory(prediction: str, actual: str) -> None:
    mem = load_memory()
    correct = prediction == actual

    mem["total_predictions"] = mem.get("total_predictions", 0) + 1
    if correct:
        mem["correct"] = mem.get("correct", 0) + 1

    w = mem["weights"]
    if correct:
        w["news"] = round(min(w["news"] + 0.02, 0.6), 4)
        w["sentiment"] = round(min(w["sentiment"] + 0.02, 0.6), 4)
    else:
        w["market"] = round(min(w["market"] + 0.02, 0.6), 4)

    total = sum(w.values())
    if total > 0:
        for k in w:
            w[k] = round(w[k] / total, 4)

    mem["weights"] = w
    save_memory(mem)


def get_accuracy() -> float:
    mem = load_memory()
    total = mem.get("total_predictions", 0)
    correct = mem.get("correct", 0)
    return round(correct / total, 4) if total > 0 else 0.0
