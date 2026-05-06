"""
Single-source WebSocket broadcaster.

One background asyncio task computes the intelligence payload every
`BROADCAST_INTERVAL_SEC`, then fans it out to every connected client.

Replaces the old per-client "compute on each tick" pattern, which made
load grow linearly with subscribers.

Puter integration: after each tick, saves state to Puter storage
(with smart cache and fallback — never blocks the broadcast loop).
"""

import asyncio
import os
import time
from typing import Optional

from fastapi import WebSocket
from logging_config import get_logger

log = get_logger("broadcast")

DEFAULT_INTERVAL = float(os.getenv("BROADCAST_INTERVAL_SEC", "10"))
SEND_TIMEOUT = 3.0


class Broadcaster:
    def __init__(self, interval: float = DEFAULT_INTERVAL):
        self._clients: set[WebSocket] = set()
        self._lock = asyncio.Lock()
        self._task: Optional[asyncio.Task] = None
        self._interval = max(2.0, interval)
        self._compute_fn = None
        self._last_payload: Optional[dict] = None
        self._last_compute_at: float = 0
        self._last_broadcast_at: float = 0
        self._tick_count: int = 0
        self._send_failures: int = 0

    def configure(self, compute_fn) -> None:
        self._compute_fn = compute_fn

    async def add(self, ws: WebSocket) -> None:
        async with self._lock:
            self._clients.add(ws)
        if self._last_payload is not None:
            try:
                await asyncio.wait_for(
                    ws.send_json({**self._last_payload, "_replay": True}),
                    timeout=SEND_TIMEOUT,
                )
            except Exception:
                pass

    async def remove(self, ws: WebSocket) -> None:
        async with self._lock:
            self._clients.discard(ws)

    async def _save_to_puter(self, payload: dict) -> None:
        try:
            from services.puter_storage import maybe_save_state
            await maybe_save_state(payload)
        except Exception as e:
            log.debug("puter save skipped: %s", e)

    async def _broadcast_once(self) -> None:
        if not self._compute_fn:
            return
        try:
            loop = asyncio.get_running_loop()
            payload = await loop.run_in_executor(None, self._compute_fn)
        except Exception as e:
            log.error("broadcast compute failed: %s", e)
            return
        if payload is None:
            return

        self._last_payload = payload
        self._last_compute_at = time.time()
        self._tick_count += 1

        asyncio.ensure_future(self._save_to_puter(payload))

        async with self._lock:
            clients = list(self._clients)

        if not clients:
            return

        envelope = {**payload, "_broadcast_ts": self._last_compute_at, "_tick": self._tick_count}
        dead = []
        for ws in clients:
            try:
                await asyncio.wait_for(ws.send_json(envelope), timeout=SEND_TIMEOUT)
            except Exception:
                dead.append(ws)
                self._send_failures += 1

        if dead:
            async with self._lock:
                for ws in dead:
                    self._clients.discard(ws)

        self._last_broadcast_at = time.time()

    async def _run(self) -> None:
        log.info("broadcaster loop starting (interval=%.1fs)", self._interval)
        while True:
            try:
                await self._broadcast_once()
            except asyncio.CancelledError:
                raise
            except Exception as e:
                log.error("broadcast loop error: %s", e)
            await asyncio.sleep(self._interval)

    def start(self) -> None:
        if self._task and not self._task.done():
            return
        loop = asyncio.get_running_loop()
        self._task = loop.create_task(self._run())

    async def stop(self) -> None:
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except (asyncio.CancelledError, Exception):
                pass

    def stats(self) -> dict:
        return {
            "subscribers":      len(self._clients),
            "interval_sec":     self._interval,
            "tick_count":       self._tick_count,
            "send_failures":    self._send_failures,
            "last_compute_age_sec":   round(time.time() - self._last_compute_at, 2) if self._last_compute_at else None,
            "last_broadcast_age_sec": round(time.time() - self._last_broadcast_at, 2) if self._last_broadcast_at else None,
            "has_payload":      self._last_payload is not None,
        }


broadcaster = Broadcaster()
