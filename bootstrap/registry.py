"""
Registry — with fail_count tracking, auto-pruning of dead sources,
compact JSON (no indent), and dirty-write optimization.
"""
import random
import json
import os
from datetime import datetime, timezone

DATA_PATH = os.path.join(os.path.dirname(__file__), "data", "registry.json")

MAX_FAIL_BEFORE_PRUNE = 6      # prune after 6 consecutive failures
MAX_SOURCES           = 60     # keep at most 60 sources (trimmed after rebuild)
MAX_BACKUPS_PER_ENTRY = 3      # reduced from 5 to save space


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
    os.makedirs(os.path.dirname(DATA_PATH), exist_ok=True)
    with open(DATA_PATH, "w") as f:
        json.dump(registry, f, separators=(",", ":"))   # compact — no indent


def load_registry() -> list[dict]:
    if not os.path.exists(DATA_PATH):
        return []
    with open(DATA_PATH) as f:
        return json.load(f)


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
    """Remove sources that have failed MAX_FAIL_BEFORE_PRUNE consecutive times."""
    before = len(registry)
    kept   = [e for e in registry if e.get("fail_count", 0) < MAX_FAIL_BEFORE_PRUNE]
    return kept, before - len(kept)
