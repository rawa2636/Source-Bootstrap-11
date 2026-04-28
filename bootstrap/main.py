import sys
import os

sys.path.insert(0, os.path.dirname(__file__))

from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from contextlib import asynccontextmanager
from scheduler import start_scheduler, refresh_registry
from utils import get_random_active, get_all_alive
from registry import load_registry
from intelligence.orchestrator import run_intelligence


@asynccontextmanager
async def lifespan(app: FastAPI):
    print("[main] Starting bootstrap layer...")
    refresh_registry()
    start_scheduler()
    yield
    print("[main] Shutting down...")


app = FastAPI(
    title="AI Source Bootstrap Layer",
    description="Loads, monitors, and serves active AI API source URLs from the no-cost-ai registry.",
    version="1.0.0",
    lifespan=lifespan,
)


@app.get("/", summary="Health check")
def home():
    return {"status": "Bootstrap Layer Running", "version": "1.0.0"}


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
    dead = sum(1 for e in reg if e.get("status") == "dead")
    unknown = total - alive - dead
    return {
        "total": total,
        "alive": alive,
        "dead": dead,
        "unknown": unknown,
    }


@app.get("/intelligence", summary="Run full AI intelligence pipeline for XAUUSD")
def intelligence():
    return run_intelligence()
