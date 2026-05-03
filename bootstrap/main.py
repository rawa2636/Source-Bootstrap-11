import sys
import os
import time
import asyncio
import threading
import collections

sys.path.insert(0, os.path.dirname(__file__))

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect, Header, Request, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from contextlib import asynccontextmanager

from logging_config import get_logger, setup_logging
from scheduler import start_scheduler, refresh_registry
from utils import get_random_active, get_all_alive
from registry import load_registry
from intelligence.orchestrator import run_intelligence
from intelligence.memory import load_memory, update_memory, get_accuracy, VALID_LABELS
from intelligence.model_pool import load_pool, select_best_models
from intelligence.macro_data import macro_snapshot
from intelligence.cot_data import fetch_gold_cot
from intelligence.mode_manager import (
    get_mode_config, set_mode, list_modes, auto_suggest, VALID_MODES,
)
from intelligence.backtester import run_backtest, factor_attribution
from broadcast import broadcaster

setup_logging()
log = get_logger("main")

FRONTEND_DIR = os.path.join(os.path.dirname(__file__), "frontend")

ADMIN_TOKEN = os.getenv("INTEL_ADMIN_TOKEN")
CORS_ORIGINS = [o.strip() for o in os.getenv("CORS_ORIGINS", "*").split(",") if o.strip()]

FEEDBACK_RATE_LIMIT = int(os.getenv("FEEDBACK_RATE_LIMIT", "30"))
FEEDBACK_WINDOW_SEC = 60

_intel_cache = {"data": None, "ts": 0}
_intel_lock  = threading.Lock()
CACHE_TTL    = 60
REFRESH_INTERVAL = 60

_feedback_hits: dict[str, collections.deque] = {}
_feedback_lock = threading.Lock()


def _refresh_cache() -> dict | None:
    try:
        data = run_intelligence()
        if data:
            with _intel_lock:
                _intel_cache["data"] = data
                _intel_cache["ts"]   = time.time()
        return data
    except Exception as e:
        log.error("cache refresh error: %s", e)
        return None


def _background_refresher():
    while True:
        _refresh_cache()
        time.sleep(REFRESH_INTERVAL)


def get_intelligence() -> dict | None:
    with _intel_lock:
        age  = time.time() - _intel_cache["ts"]
        data = _intel_cache["data"]
    if data and age < CACHE_TTL:
        return data
    return _refresh_cache()


def _initial_pool_pick():
    try:
        select_best_models(k=3)
    except Exception as e:
        log.error("initial model pool selection failed: %s", e)


def require_admin(x_admin_token: str | None = Header(default=None)):
    if not ADMIN_TOKEN:
        return
    if x_admin_token != ADMIN_TOKEN:
        raise HTTPException(status_code=401, detail="invalid admin token")


def _client_ip(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    if fwd:
        return fwd.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def rate_limit_feedback(request: Request) -> None:
    ip = _client_ip(request)
    now = time.time()
    with _feedback_lock:
        bucket = _feedback_hits.setdefault(ip, collections.deque())
        while bucket and now - bucket[0] > FEEDBACK_WINDOW_SEC:
            bucket.popleft()
        if len(bucket) >= FEEDBACK_RATE_LIMIT:
            raise HTTPException(
                status_code=429,
                detail=f"rate limit exceeded — max {FEEDBACK_RATE_LIMIT} feedback calls / {FEEDBACK_WINDOW_SEC}s",
            )
        bucket.append(now)


@asynccontextmanager
async def lifespan(app: FastAPI):
    log.info("starting bootstrap layer v3.5.0")
    if not ADMIN_TOKEN:
        log.warning("INTEL_ADMIN_TOKEN not set — /feedback and /models/refresh are publicly callable")
    refresh_registry()
    start_scheduler()
    threading.Thread(target=_initial_pool_pick, daemon=True).start()
    threading.Thread(target=_refresh_cache, daemon=True).start()
    threading.Thread(target=_background_refresher, daemon=True).start()
    broadcaster.configure(get_intelligence)
    broadcaster.start()
    log.info("broadcast loop started")
    yield
    log.info("shutting down")
    await broadcaster.stop()


app = FastAPI(
    title="AI Gold Intelligence",
    description="Bootstrap layer + XAUUSD intelligence pipeline with self-learning memory.",
    version="3.5.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)

app.mount("/ui", StaticFiles(directory=FRONTEND_DIR), name="ui")


@app.get("/", summary="Serve live dashboard")
def dashboard():
    return FileResponse(os.path.join(FRONTEND_DIR, "index.html"))


@app.get("/api/health", summary="API health check")
def health():
    with _intel_lock:
        age = round(time.time() - _intel_cache["ts"], 1)
    return {
        "status": "running",
        "version": "3.5.0",
        "cache_age_sec": age,
        "admin_token_required": bool(ADMIN_TOKEN),
    }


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
    total   = len(reg)
    alive   = sum(1 for e in reg if e.get("status") == "alive")
    dead    = sum(1 for e in reg if e.get("status") == "dead")
    unknown = total - alive - dead
    return {"total": total, "alive": alive, "dead": dead, "unknown": unknown}


@app.get("/intelligence", summary="Run full AI intelligence pipeline for XAUUSD")
def intelligence():
    data = get_intelligence()
    if data is None:
        raise HTTPException(status_code=503, detail="Intelligence pipeline warming up — retry in 10s")
    return data


@app.get("/memory", summary="Inspect current self-learning memory state")
def memory_state():
    mem = load_memory()
    return {
        "weights":           mem.get("weights", {}),
        "total_predictions": mem.get("total_predictions", 0),
        "correct":           mem.get("correct", 0),
        "accuracy":          get_accuracy(),
    }


@app.post(
    "/feedback",
    summary="Feed prediction result back into memory for self-learning",
    dependencies=[Depends(rate_limit_feedback), Depends(require_admin)],
)
def feedback(prediction: str, actual: str):
    if prediction not in VALID_LABELS or actual not in VALID_LABELS:
        raise HTTPException(
            status_code=422,
            detail=f"prediction and actual must be one of {sorted(VALID_LABELS)}",
        )
    try:
        update_memory(prediction, actual)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    return {"status": "updated", "accuracy": get_accuracy()}


@app.get("/macro", summary="Real macro snapshot — gold OHLC, 10Y yield, VIX, DXY")
def macro():
    return macro_snapshot()


@app.get("/cot", summary="Latest CFTC Commitments of Traders for gold")
def cot():
    data = fetch_gold_cot()
    if data is None:
        raise HTTPException(status_code=503, detail="CFTC COT data unavailable — retry later")
    return data


@app.get("/mode", summary="List trading modes and the currently active one")
def get_modes():
    return list_modes()


@app.post("/mode", summary="Activate a trading mode")
def post_mode(mode: str, x_admin_token: str | None = Header(default=None)):
    require_admin(x_admin_token)
    if mode not in VALID_MODES:
        raise HTTPException(
            status_code=422,
            detail=f"mode must be one of {sorted(VALID_MODES)}",
        )
    cfg = set_mode(mode)
    log.info("trading mode set to %s", mode)
    return {"status": "ok", "active": cfg}


@app.get("/mode/auto", summary="Suggest a trading mode for the current regime")
def mode_auto():
    macro_data = macro_snapshot()
    cot_data = fetch_gold_cot()
    return auto_suggest(macro=macro_data, cot=cot_data, market=None)


@app.get("/backtest", summary="Run a real historical backtest of the signal engine")
def backtest(
    mode: str = "DAILY",
    rng: str = "2y",
    horizon: int = 10,
    refresh: bool = False,
):
    if mode not in VALID_MODES:
        raise HTTPException(
            status_code=422,
            detail=f"mode must be one of {sorted(VALID_MODES)}",
        )
    if horizon < 1 or horizon > 60:
        raise HTTPException(status_code=422, detail="horizon must be 1..60")
    return run_backtest(mode=mode, rng=rng, horizon=horizon, force_refresh=refresh)


@app.get("/backtest/factors", summary="Factor attribution — re-run with each macro factor disabled")
def backtest_factors(mode: str = "DAILY", rng: str = "2y", horizon: int = 10):
    if mode not in VALID_MODES:
        raise HTTPException(
            status_code=422,
            detail=f"mode must be one of {sorted(VALID_MODES)}",
        )
    return factor_attribution(mode=mode, rng=rng, horizon=horizon)


@app.get("/models/pool", summary="Active model pool — fastest + strongest models")
def model_pool():
    return {"models": load_pool()}


@app.post(
    "/models/refresh",
    summary="Force re-selection of the active model pool",
    dependencies=[Depends(require_admin)],
)
def model_pool_refresh(k: int = 3):
    if k < 1 or k > 20:
        raise HTTPException(status_code=422, detail="k must be between 1 and 20")
    best = select_best_models(k=k)
    return {"selected": len(best), "models": best}


@app.websocket("/live")
async def live_ws(ws: WebSocket):
    await ws.accept()
    await broadcaster.add(ws)
    try:
        while True:
            await ws.receive_text()
    except WebSocketDisconnect:
        pass
    except Exception as e:
        log.warning("live_ws error: %s", e)
    finally:
        await broadcaster.remove(ws)


@app.get("/live/stats", summary="Broadcaster stats — subscribers, ticks, payload age")
def live_stats():
    return broadcaster.stats()
