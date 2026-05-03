import random
from registry import load_registry
from failover import get_active_source


def get_random_active() -> str | None:
    reg = load_registry()
    if not reg:
        return None

    shuffled = random.sample(reg, len(reg))
    for entry in shuffled:
        src = get_active_source(entry)
        if src:
            return src

    return None


def get_all_alive() -> list[str]:
    """Return pre-checked alive sources from registry (no live HTTP calls)."""
    reg = load_registry()
    return [e["primary"] for e in reg if e.get("status") == "alive"]
