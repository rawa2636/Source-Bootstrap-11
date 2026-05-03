import sys
import os
import time
import threading

sys.path.insert(0, os.path.dirname(__file__))

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from contextlib import asynccontextmanager
from scheduler import start_scheduler, refresh_registry
from utils import get_random_active, get_all_alive
from registry import load_registry
from intelligence.orchestrator import run_intelligence
from intelligence.memory import load_memory, update_memory, get_accuracy
from intelligence.storage_manager import get_storage_stats, run_cleanup

FRONTEND_DIR = os.path.join(os.path.dirname(__file__), "frontend")

# ── Intelligence cache (30-second TTL) ──────────────────────────────────────
_intel_cache: dict = {"data": None, "ts": 0}
_intel_lock         = threading.Lock()
CACHE_TTL           = 30


def _refresh_cache() -> dict:
    data = run_intelligence()
    with _intel_lock:
        _intel_cache["data"] = data
        _intel_cache["ts"]   = time.time()
    return data


def get_intelligence() -> dict:
    with _intel_lock:
        if _intel_cache["data"] and (time.time() - _intel_cache["ts"]) < CACHE_TTL:
            return _intel_cache["data"]
    return _refresh_cache()


@asynccontextmanager
async def lifespan(app: FastAPI):
    print("[main] Starting unified brain bootstrap layer...")
    refresh_registry()
    start_scheduler()
    threading.Thread(target=_refresh_cache, daemon=True).start()
    yield
    print("[main] Shutting down...")


app = FastAPI(
    title="AI Gold Intelligence — Unified Brain",
    description="Bootstrap layer + multi-agent pipeline (OrderFlow/Trap/Macro/Fusion/Risk)",
    version="3.0.0",
    lifespan=lifespan,
)

app.mount("/ui", StaticFiles(directory=FRONTEND_DIR), name="ui")


# ── Dashboard ────────────────────────────────────────────────────────────────
@app.get("/", summary="Serve live dashboard")
def dashboard():
    return FileResponse(os.path.join(FRONTEND_DIR, "index.html"))


# ── Intelligence ─────────────────────────────────────────────────────────────
@app.get("/intelligence", summary="Unified brain pipeline — full decision")
def intelligence():
    return get_intelligence()


# ── Memory ───────────────────────────────────────────────────────────────────
@app.get("/memory", summary="Self-learning memory state")
def memory_state():
    mem = load_memory()
    return {
        "weights":            mem.get("weights", {}),
        "total_predictions":  mem.get("total_predictions", 0),
        "correct":            mem.get("correct", 0),
        "accuracy":           get_accuracy(),
        "history_count":      len(mem.get("prediction_history", [])),
    }


@app.post("/feedback", summary="Feed prediction result back into memory")
def feedback(prediction: str, actual: str):
    update_memory(prediction, actual)
    return {"status": "updated", "accuracy": get_accuracy()}


# ── Storage ───────────────────────────────────────────────────────────────────
@app.get("/storage/stats", summary="Disk usage and storage health")
def storage_stats():
    return get_storage_stats()


@app.post("/storage/cleanup", summary="Trigger manual storage cleanup")
def storage_cleanup():
    result = run_cleanup()
    return {"status": "cleaned", **result}


# ── Registry ─────────────────────────────────────────────────────────────────
@app.get("/registry/stats", summary="Registry statistics")
def registry_stats():
    reg     = load_registry()
    total   = len(reg)
    alive   = sum(1 for e in reg if e.get("status") == "alive")
    dead    = sum(1 for e in reg if e.get("status") == "dead")
    unknown = total - alive - dead
    return {"total": total, "alive": alive, "dead": dead, "unknown": unknown}


@app.get("/sources/alive", summary="List alive sources")
def alive_sources():
    sources = get_all_alive()
    return {"count": len(sources), "sources": sources}


@app.get("/source", summary="Get a random active source")
def get_source():
    src = get_random_active()
    if src is None:
        raise HTTPException(status_code=503, detail="No active sources available")
    return {"active_source": src}


@app.get("/api/health", summary="API health check")
def health():
    return {"status": "running", "version": "3.0.0"}
