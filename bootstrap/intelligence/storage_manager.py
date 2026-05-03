"""
Storage Manager — unified brain component for disk hygiene.
Monitors usage, cleans __pycache__, rotates data files,
and enforces size caps across the bootstrap layer.
"""
import os
import shutil
import json
import time
from pathlib import Path

BASE_DIR   = Path(__file__).parent.parent
DATA_DIR   = BASE_DIR / "data"
MAX_MEMORY_PREDICTIONS = 500   # rolling window cap for prediction history
MAX_REGISTRY_BYTES     = 50_000  # 50 KB hard cap for registry.json
MAX_DATA_DIR_BYTES     = 2_000_000  # 2 MB hard cap for entire data/ dir

# ── Disk usage ────────────────────────────────────────────────────────────────

def dir_size(path: Path) -> int:
    """Return total bytes under path."""
    total = 0
    try:
        for f in path.rglob("*"):
            if f.is_file():
                total += f.stat().st_size
    except Exception:
        pass
    return total


def get_storage_stats() -> dict:
    bootstrap_bytes  = dir_size(BASE_DIR)
    data_bytes       = dir_size(DATA_DIR)
    pycache_bytes    = sum(
        dir_size(p) for p in BASE_DIR.rglob("__pycache__") if p.is_dir()
    )
    files = {}
    for f in DATA_DIR.iterdir():
        if f.is_file():
            files[f.name] = f.stat().st_size
    return {
        "bootstrap_total_kb": round(bootstrap_bytes / 1024, 1),
        "data_dir_kb":        round(data_bytes / 1024, 1),
        "pycache_kb":         round(pycache_bytes / 1024, 1),
        "data_files":         {k: f"{v} B" for k, v in files.items()},
        "registry_ok":        (DATA_DIR / "registry.json").stat().st_size < MAX_REGISTRY_BYTES
                               if (DATA_DIR / "registry.json").exists() else True,
        "checked_at":         time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }


# ── __pycache__ cleanup ───────────────────────────────────────────────────────

def clean_pycache() -> int:
    """Remove all __pycache__ dirs. Returns bytes freed."""
    freed = 0
    for p in list(BASE_DIR.rglob("__pycache__")):
        if p.is_dir():
            freed += dir_size(p)
            shutil.rmtree(p, ignore_errors=True)
    return freed


# ── Memory file cap ───────────────────────────────────────────────────────────

def cap_memory_file() -> None:
    """Trim prediction_history in memory.json to MAX_MEMORY_PREDICTIONS."""
    mem_path = DATA_DIR / "memory.json"
    if not mem_path.exists():
        return
    try:
        with open(mem_path) as f:
            mem = json.load(f)
        history = mem.get("prediction_history", [])
        if len(history) > MAX_MEMORY_PREDICTIONS:
            mem["prediction_history"] = history[-MAX_MEMORY_PREDICTIONS:]
            with open(mem_path, "w") as f:
                json.dump(mem, f, separators=(",", ":"))
    except Exception:
        pass


# ── Registry size guard ───────────────────────────────────────────────────────

def check_registry_size() -> bool:
    """Return True if registry.json is within size limits."""
    reg_path = DATA_DIR / "registry.json"
    if not reg_path.exists():
        return True
    return reg_path.stat().st_size < MAX_REGISTRY_BYTES


# ── Full cleanup cycle ────────────────────────────────────────────────────────

def run_cleanup() -> dict:
    pycache_freed = clean_pycache()
    cap_memory_file()
    reg_ok = check_registry_size()
    stats  = get_storage_stats()
    print(
        f"[storage] Cleanup done — pycache freed {pycache_freed//1024}KB, "
        f"data_dir={stats['data_dir_kb']}KB, registry_ok={reg_ok}"
    )
    return {
        "pycache_freed_kb": round(pycache_freed / 1024, 1),
        "registry_ok":      reg_ok,
        **stats,
    }
