"""
Concurrency-safe JSON read/write helper.

All persistence in this app (registry, memory, model pool, price history)
funnels through this module so a single discipline guarantees:

  * `fcntl` advisory file lock — protects against multi-process races
    (e.g. uvicorn `--reload` and the background scheduler running
    side-by-side).
  * Per-path `threading.Lock` — protects against multi-thread races
    inside the same process (request threads + APScheduler + the
    intelligence background refresher all touch these files).
  * Atomic replace via a unique temp file (`<path>.<pid>.<uuid>.tmp`)
    + `fsync` so partial writes never reach the readable path.
  * Best-effort cleanup of orphan temp files on error.

Read failures (missing file, partial JSON) return the supplied default
rather than raising — every caller already had to handle "no data yet"
on the cold-start path.
"""

import fcntl
import json
import os
import threading
import uuid
from typing import Any

_locks: dict[str, threading.Lock] = {}
_locks_master = threading.Lock()


def _lock_for(path: str) -> threading.Lock:
    with _locks_master:
        lock = _locks.get(path)
        if lock is None:
            lock = threading.Lock()
            _locks[path] = lock
        return lock


def read_json(path: str, default: Any = None) -> Any:
    if not os.path.exists(path):
        return default
    try:
        with open(path, "r") as f:
            fcntl.flock(f.fileno(), fcntl.LOCK_SH)
            try:
                return json.load(f)
            finally:
                fcntl.flock(f.fileno(), fcntl.LOCK_UN)
    except (json.JSONDecodeError, OSError, ValueError):
        return default


def write_json(path: str, data: Any, indent: int | None = None) -> None:
    parent = os.path.dirname(path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    lock = _lock_for(path)
    with lock:
        tmp = f"{path}.{os.getpid()}.{uuid.uuid4().hex}.tmp"
        try:
            with open(tmp, "w") as f:
                fcntl.flock(f.fileno(), fcntl.LOCK_EX)
                try:
                    json.dump(data, f, indent=indent)
                    f.flush()
                    os.fsync(f.fileno())
                finally:
                    fcntl.flock(f.fileno(), fcntl.LOCK_UN)
            os.replace(tmp, path)
        except Exception:
            try:
                if os.path.exists(tmp):
                    os.remove(tmp)
            except OSError:
                pass
            raise
