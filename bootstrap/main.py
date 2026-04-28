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

FRONTEND_DIR = os.path.join(os.path.dirname(__file__), "frontend")

# ── Intelligence cache (30-second TTL) ──
_intel_cache = {"data": None, "ts": 0}
_intel_lock = threading.Lock()
CACHE_TTL = 30


def _refresh_cache():
    data = run_intelligence()
    with _intel_lock:
        _intel_cache["data"] = data
        _intel_cache["ts"]   = time.time()
    return data


def get_intelligence():
    with _intel_lock:
        age = time.time() - _intel_cache["ts"]
        if _intel_cache["data"] and age < CACHE_TTL:
            return _intel_cache["data"]
    return _refresh_cache()


@asynccontextmanager
async def lifespan(app: FastAPI):
    print("[main] Starting bootstrap layer...")
    refresh_registry()
    start_scheduler()
    # Warm up cache in background
    t = threading.Thread(target=_refresh_cache, daemon=True)
    t.start()
    yield
    print("[main] Shutting down...")


app = FastAPI(
    title="AI Gold Intelligence",
    description="Bootstrap layer + XAUUSD intelligence pipeline with self-learning memory.",
    version="2.0.0",
    lifespan=lifespan,
)

app.mount("/ui", StaticFiles(directory=FRONTEND_DIR), name="ui")


@app.get("/", summary="Serve live dashboard")
def dashboard():
    return FileResponse(os.path.join(FRONTEND_DIR, "index.html"))


@app.get("/api/health", summary="API health check")
def health():
    return {"status": "running", "version": "2.0.0"}


@app.get("/source", summary="Get a random active source")
def get_source():
    src = get_random_active()
    if src is None:
        raise HTTPException(status_code=503, detail="No active sources available")
    return {"active_source": src}


@app.get("/sources/alive", summary="List all currently alive sources")
def alive_sources():
    sources = get_all_alive()
    return {"count": len(sources), "sources": sources}


@app.get("/registry", summary="Full registry dump")
def registry():
    return load_registry()


@app.get("/registry/stats", summary="Registry statistics")
def registry_stats():
    reg = load_registry()
    total = len(reg)
    alive = sum(1 for e in reg if e.get("status") == "alive")
    dead  = sum(1 for e in reg if e.get("status") == "dead")
    unknown = total - alive - dead
    return {"total": total, "alive": alive, "dead": dead, "unknown": unknown}


@app.get("/intelligence", summary="Run full AI intelligence pipeline for XAUUSD")
def intelligence():
    return get_intelligence()


@app.get("/memory", summary="Inspect current self-learning memory state")
def memory_state():
    mem = load_memory()
    return {
        "weights": mem.get("weights", {}),
        "total_predictions": mem.get("total_predictions", 0),
        "correct": mem.get("correct", 0),
        "accuracy": get_accuracy(),
    }


@app.post("/feedback", summary="Feed prediction result back into memory for self-learning")
def feedback(prediction: str, actual: str):
    update_memory(prediction, actual)
    return {"status": "updated", "accuracy": get_accuracy()}
