import os
import random
from datetime import datetime, timezone

from atomic_json import read_json, write_json

DATA_PATH = os.path.join(os.path.dirname(__file__), "data", "registry.json")

MAX_FAIL_BEFORE_PRUNE = 6
MAX_SOURCES           = 60
MAX_BACKUPS_PER_ENTRY = 3


def build_registry(links: list[str]) -> list[dict]:
    existing = {e["primary"]: e for e in load_registry()}
    links    = list(set(links))[:MAX_SOURCES]

    registry = []
    for link in links:
        prev    = existing.get(link, {})
        others  = [l for l in links if l != link]
        backups = random.sample(others, min(MAX_BACKUPS_PER_ENTRY, len(others)))
        registry.append({
            "primary":      link,
            "backup":       backups,
            "last_checked": prev.get("last_checked"),
            "status":       prev.get("status", "unknown"),
            "fail_count":   prev.get("fail_count", 0),
        })

    save_registry(registry)
    return registry


def save_registry(registry: list[dict]) -> None:
    write_json(DATA_PATH, registry)


def load_registry() -> list[dict]:
    data = read_json(DATA_PATH, default=[])
    return data if isinstance(data, list) else []


def mark_checked(entry: dict, alive: bool) -> dict:
    entry["last_checked"] = datetime.now(timezone.utc).isoformat()
    if alive:
        entry["status"]     = "alive"
        entry["fail_count"] = 0
    else:
        entry["status"]     = "dead"
        entry["fail_count"] = entry.get("fail_count", 0) + 1
    return entry


def prune_dead(registry: list[dict]) -> tuple[list[dict], int]:
    before = len(registry)
    kept   = [e for e in registry if e.get("fail_count", 0) < MAX_FAIL_BEFORE_PRUNE]
    return kept, before - len(kept)
