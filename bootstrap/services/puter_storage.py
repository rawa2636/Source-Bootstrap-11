"""
Puter Hybrid Storage Layer
--------------------------
- يكتب الحالة إلى Puter كطبقة تخزين خارجية
- كاش محلي بـ TTL = 5 ثواني لتجنّب القراءة المتكررة
- Fallback تلقائي إلى ملفات JSON محلية عند فشل Puter
- retry logic: 3 محاولات، timeout=3s، delay=0.5s
- لا يوقف النظام أبداً عند فشل Puter
"""

import asyncio
import json
import os
import time
from pathlib import Path

import httpx

PUTER_API = "https://api.puter.com/fs"
CACHE_TTL = 5.0
MAX_HISTORY = 200
RETRY_COUNT = 3
RETRY_DELAY = 0.5
TIMEOUT_SEC = 3.0

_cache: dict = {}

LOCAL_FALLBACK_DIR = Path(os.path.dirname(__file__)).parent / "data" / "puter_fallback"
LOCAL_FALLBACK_DIR.mkdir(parents=True, exist_ok=True)

_last_saved_decision: dict | None = None
_last_save_ts: float = 0.0
SAVE_INTERVAL = 5.0


def _local_path(path: str) -> Path:
    safe = path.replace("/", "__").replace(":", "_")
    if safe.endswith(".json"):
        return LOCAL_FALLBACK_DIR / safe
    return LOCAL_FALLBACK_DIR / f"{safe}.json"


def _local_write(path: str, data) -> None:
    try:
        _local_path(path).write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    except Exception:
        pass


def _local_read(path: str):
    try:
        p = _local_path(path)
        if p.exists():
            return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        pass
    return None


async def puter_write(path: str, data) -> bool:
    payload = json.dumps(data, ensure_ascii=False)

    for attempt in range(RETRY_COUNT):
        try:
            async with httpx.AsyncClient(timeout=TIMEOUT_SEC) as client:
                r = await client.post(
                    f"{PUTER_API}/write",
                    json={"path": path, "content": payload},
                )
                if r.status_code < 400:
                    _cache[path] = {"data": data, "ts": time.time()}
                    _local_write(path, data)
                    return True
        except Exception:
            pass
        if attempt < RETRY_COUNT - 1:
            await asyncio.sleep(RETRY_DELAY)

    _local_write(path, data)
    _cache[path] = {"data": data, "ts": time.time()}
    return False


async def puter_read(path: str):
    now = time.time()

    cached = _cache.get(path)
    if cached and (now - cached["ts"]) < CACHE_TTL:
        return cached["data"]

    for attempt in range(RETRY_COUNT):
        try:
            async with httpx.AsyncClient(timeout=TIMEOUT_SEC) as client:
                r = await client.post(
                    f"{PUTER_API}/read",
                    json={"path": path},
                )
                if r.status_code < 400:
                    data = json.loads(r.text)
                    _cache[path] = {"data": data, "ts": now}
                    _local_write(path, data)
                    return data
        except Exception:
            pass
        if attempt < RETRY_COUNT - 1:
            await asyncio.sleep(RETRY_DELAY)

    local = _local_read(path)
    if local is not None:
        _cache[path] = {"data": local, "ts": now}
    return local


async def puter_append(path: str, data) -> bool:
    existing = await puter_read(path)
    if not isinstance(existing, list):
        existing = []
    existing.append(data)
    if len(existing) > MAX_HISTORY:
        existing = existing[-MAX_HISTORY:]
    return await puter_write(path, existing)


def _decision_changed(new_decision: dict) -> bool:
    global _last_saved_decision
    if _last_saved_decision is None:
        return True
    sig_old = _last_saved_decision.get("signal", {}).get("label")
    sig_new = new_decision.get("signal", {}).get("label")
    return sig_old != sig_new


async def maybe_save_state(decision: dict) -> None:
    global _last_saved_decision, _last_save_ts

    now = time.time()
    changed = _decision_changed(decision)
    due = (now - _last_save_ts) >= SAVE_INTERVAL

    if not (changed or due):
        return

    _last_saved_decision = decision
    _last_save_ts = now

    state_payload = {
        "signal":    decision.get("signal"),
        "market":    decision.get("market"),
        "timing":    decision.get("timing"),
        "timestamp": now,
    }

    await asyncio.gather(
        puter_write("mothana/state.json", state_payload),
        puter_append("mothana/history.json", state_payload),
        return_exceptions=True,
    )
