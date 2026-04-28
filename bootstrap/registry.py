import random
import json
import os
from datetime import datetime, timezone

DATA_PATH = os.path.join(os.path.dirname(__file__), "data", "registry.json")


def build_registry(links: list[str]) -> list[dict]:
    registry = []

    for link in links:
        candidates = [l for l in links if l != link]
        backups = random.sample(candidates, min(5, len(candidates)))
        registry.append({
            "primary": link,
            "backup": backups,
            "last_checked": None,
            "status": "unknown",
        })

    save_registry(registry)
    return registry


def save_registry(registry: list[dict]) -> None:
    os.makedirs(os.path.dirname(DATA_PATH), exist_ok=True)
    with open(DATA_PATH, "w") as f:
        json.dump(registry, f, indent=2)


def load_registry() -> list[dict]:
    if not os.path.exists(DATA_PATH):
        return []
    with open(DATA_PATH) as f:
        return json.load(f)


def mark_checked(entry: dict, alive: bool) -> dict:
    entry["last_checked"] = datetime.now(timezone.utc).isoformat()
    entry["status"] = "alive" if alive else "dead"
    return entry
