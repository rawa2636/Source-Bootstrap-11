"""
Model Pool — Dynamic "Fastest + Strongest" Selection Layer
==========================================================
Periodically tests every alive endpoint in the registry, scores each one
by latency + response quality + stability, then keeps only the top K models
in an active pool (data/model_pool.json).
"""

import os
import sys
import time
import requests
from concurrent.futures import ThreadPoolExecutor, as_completed

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from registry import load_registry  # noqa: E402
from atomic_json import read_json, write_json  # noqa: E402
from logging_config import get_logger  # noqa: E402

log = get_logger("model_pool")

POOL_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "model_pool.json")
TEST_PROMPT = "Summarize gold news in one sentence."
TEST_TIMEOUT = 4
MAX_WORKERS = 16


def save_pool(pool: list[dict]) -> None:
    write_json(POOL_PATH, {"updated_at": time.time(), "models": pool}, indent=2)


def load_pool() -> list[dict]:
    data = read_json(POOL_PATH, default={})
    if not isinstance(data, dict):
        return []
    return data.get("models", []) or []


def score_model(url: str) -> dict | None:
    t0 = time.time()
    text = ""
    status = 0
    try:
        try:
            r = requests.post(url, json={"prompt": TEST_PROMPT}, timeout=TEST_TIMEOUT)
            status = r.status_code
            text = r.text or ""
        except Exception:
            r = requests.get(url, timeout=TEST_TIMEOUT, allow_redirects=True)
            status = r.status_code
            text = r.text or ""
    except Exception:
        return None

    dt = time.time() - t0
    if status >= 500 or status == 0:
        return None

    quality = min(len(text), 500) / 500
    speed   = 1.0 / max(dt, 0.05)
    score   = speed * 0.7 + quality * 0.3

    return {
        "url":     url,
        "latency": round(dt, 3),
        "quality": round(quality, 3),
        "score":   round(score, 3),
        "status":  status,
    }


def select_best_models(k: int = 3, limit: int = 98) -> list[dict]:
    reg = load_registry()
    if not reg:
        return []

    candidates = [e["primary"] for e in reg[:limit] if e.get("primary")]

    results: list[dict] = []
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as pool:
        futures = {pool.submit(score_model, url): url for url in candidates}
        try:
            for fut in as_completed(futures, timeout=90):
                try:
                    res = fut.result()
                    if res:
                        results.append(res)
                except Exception:
                    pass
        except TimeoutError:
            for fut in futures:
                if fut.done():
                    try:
                        res = fut.result()
                        if res:
                            results.append(res)
                    except Exception:
                        pass

    ranked = sorted(results, key=lambda x: -x["score"])
    best = ranked[:max(1, k)]
    save_pool(best)
    log.info(
        "tested %d endpoints — kept top %d (best score=%s)",
        len(candidates), len(best), best[0]["score"] if best else 0,
    )
    return best


def get_active_pool_urls() -> list[str]:
    return [m["url"] for m in load_pool() if m.get("url")]
