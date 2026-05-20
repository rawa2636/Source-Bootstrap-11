import sys
import os
import time
import asyncio
import threading
import collections

sys.path.insert(0, os.path.dirname(__file__))

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect, Header, Request, Depends, Query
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
from intelligence.smart_money import analyze_smart_money
from intelligence.price_history import load_history as load_price_history
from intelligence.mode_manager import (
    get_mode_config, set_mode, list_modes, auto_suggest, VALID_MODES,
)
from intelligence.backtester import run_backtest, factor_attribution
from broadcast import broadcaster

from agents.orderflow import run_orderflow
from agents.trap_agent import run_trap as run_trap_agent
from agents.macro_agent import run_macro as run_macro_agent
from core.mode_agent import run_all_modes, auto_select
from core.fusion import fuse as fuse_decision
from core.risk import compute_risk, get_state as get_risk_state
from core.execution import execute as execute_order
from core.performance_memory import (
    record as record_performance,
    get_performance,
    get_accuracy as perf_accuracy,
)

setup_logging()
log = get_logger("main")

FRONTEND_DIR = os.path.join(os.path.dirname(__file__), "frontend")

ADMIN_TOKEN = os.getenv("INTEL_ADMIN_TOKEN")
CORS_ORIGINS = [o.strip() for o in os.getenv("CORS_ORIGINS", "*").split(",") if o.strip()]

FEEDBACK_RATE_LIMIT = int(os.getenv("FEEDBACK_RATE_LIMIT", "30"))
FEEDBACK_WINDOW_SEC = 60

_intel_cache    = {"data": None, "ts": 0}
_intel_lock     = threading.Lock()
_refresh_running = threading.Event()
CACHE_TTL        = 90
REFRESH_INTERVAL = 120

_feedback_hits: dict[str, collections.deque] = {}
_feedback_lock = threading.Lock()


def _refresh_cache() -> dict | None:
    if _refresh_running.is_set():
        with _intel_lock:
            return _intel_cache["data"]
    _refresh_running.set()
    try:
        data = run_intelligence()
        if data:
            with _intel_lock:
                _intel_cache["data"] = data
                _intel_cache["ts"]   = time.time()
        return data
    except Exception as e:
        log.warning("cache refresh skipped: %s", e)
        with _intel_lock:
            return _intel_cache["data"]
    finally:
        _refresh_running.clear()


def _background_refresher():
    while True:
        time.sleep(REFRESH_INTERVAL)
        _refresh_cache()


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


@app.get("/storage/status", summary="Puter hybrid storage layer status")
async def storage_status():
    try:
        from services.puter_storage import _cache, _last_save_ts, LOCAL_FALLBACK_DIR
        import os as _os
        fallback_files = list(LOCAL_FALLBACK_DIR.glob("*.json")) if LOCAL_FALLBACK_DIR.exists() else []
        return {
            "cache_keys": list(_cache.keys()),
            "last_save_ts": _last_save_ts,
            "last_save_age_sec": round(time.time() - _last_save_ts, 1) if _last_save_ts else None,
            "fallback_dir": str(LOCAL_FALLBACK_DIR),
            "fallback_files": [f.name for f in fallback_files],
        }
    except Exception as e:
        return {"error": str(e)}


# ─────────────────────────────────────────────────────────────────────────────
#  NEURAL NETWORK DECISION ENGINE  (المخطط 1 — الشبكة العصبية المؤسسية)
# ─────────────────────────────────────────────────────────────────────────────

def _quality_penalty(intel: dict) -> tuple[float, list[str]]:
    """تحسب عقوبة الجودة بناءً على عمر البيانات وصحتها."""
    flags: list[str] = []
    penalty = 0.0
    age = time.time() - _intel_cache.get("ts", 0)
    if age > 90:
        penalty += 0.15
        flags.append(f"stale_data: {int(age)}s")
    price = (intel.get("market") or {}).get("xauusd", 0)
    if not price or price <= 0:
        penalty += 0.40
        flags.append("invalid_price")
    if intel.get("news_count", 0) < 3:
        penalty += 0.10
        flags.append("low_news_count")
    return penalty, flags


@app.get("/decision", summary="Institutional Neural Network Decision Engine")
def decision_endpoint():
    """
    المحرك الرئيسي — شبكة عصبية تربط جميع الوكلاء:
    Adapter → Validation → Agents (OrderFlow/Trap/Macro) →
    Mode Brains (LONG/DAILY/MID/SCALP) → Fusion → Risk → Execution
    """
    intel = get_intelligence()
    if intel is None:
        raise HTTPException(status_code=503, detail="Pipeline warming up — retry in 10s")

    signal     = intel.get("signal", {})
    market     = intel.get("market", {})
    levels     = intel.get("levels", {})
    sentiment  = intel.get("sentiment", {})
    traps_raw  = intel.get("traps", {})
    macro_data = intel.get("macro") or macro_snapshot()
    cot_data   = intel.get("cot")

    price      = market.get("xauusd", 0)
    base_conf  = signal.get("confidence", 0.0)
    base_dir   = signal.get("direction", "WAIT")

    # ── 1. Validation ─────────────────────────────────────────────
    penalty, flags = _quality_penalty(intel)

    # ── 2. Agent Layer ────────────────────────────────────────────
    of_out   = run_orderflow(price, base_dir, base_conf, levels, market, macro_data)
    trap_out = run_trap_agent(price, base_dir, base_conf, levels, sentiment, macro_data, cot_data, traps_raw)
    macro_out = run_macro_agent(macro_data, cot_data)

    agents = {
        "orderflow": of_out,
        "trap":      trap_out,
        "macro":     macro_out,
    }

    # ── 3. Mode Brains (4 independent "عقول") ─────────────────────
    modes_results = run_all_modes(base_dir, base_conf, agents)

    # ── 4. AUTO Selector ─────────────────────────────────────────
    auto_result = auto_select(modes_results)

    # ── 5. Fusion ─────────────────────────────────────────────────
    fusion_result = fuse_decision(intel, auto_result, modes_results, penalty)

    final_action = fusion_result["final_action"]
    fused_conf   = fusion_result["fused_conf"]

    # ── 6. Risk Manager ──────────────────────────────────────────
    risk = compute_risk(fused_conf, trap_out["trap_score"], fused_conf)

    # ── 7. Execution (mode-aware SL/TP) ──────────────────────────
    active_mode_cfg = get_mode_config()
    exec_result = execute_order(final_action, risk, price, signal, active_mode_cfg)

    # ── 8. Smart Money Intelligence ───────────────────────────────
    price_history = load_price_history()
    smart_money = analyze_smart_money(
        price, levels, market, cot_data, price_history, signal
    )

    return {
        "version":     "3.5.0",
        "timestamp":   time.time(),
        "price":       price,
        "quality":     {"penalty": penalty, "flags": flags},
        "agents": {
            "orderflow": of_out,
            "trap":      trap_out,
            "macro":     macro_out,
        },
        "mode_brains": modes_results,
        "auto": {
            "winner":     auto_result.get("mode"),
            "decision":   auto_result.get("decision"),
            "score":      auto_result.get("score"),
            "reason":     auto_result.get("auto_reason"),
            "votes":      {
                "BUY":  auto_result.get("buy_votes", 0),
                "SELL": auto_result.get("sell_votes", 0),
            },
        },
        "fusion":    fusion_result,
        "final":     {
            "action":     final_action,
            "confidence": fused_conf,
            "tier":       fusion_result.get("confidence_tier"),
        },
        "risk":      risk,
        "execution":   exec_result,
        "smart_money": smart_money,
        "active_mode": active_mode_cfg.get("tf", "D1") if active_mode_cfg else "D1",
        "base_signal": {
            "direction":  base_dir,
            "confidence": base_conf,
            "score":      signal.get("score"),
            "entry":      signal.get("entry"),
            "stop_loss":  signal.get("stop_loss"),
        },
    }


@app.post("/performance", summary="Record agent performance outcome for self-learning")
def performance_record(mode: str, decision: str, outcome: str):
    if mode not in {"LONG", "DAILY", "MID", "SCALP", "AUTO"}:
        raise HTTPException(status_code=422, detail="mode must be LONG/DAILY/MID/SCALP/AUTO")
    if outcome not in {"correct", "incorrect", "partial"}:
        raise HTTPException(status_code=422, detail="outcome must be correct/incorrect/partial")
    return record_performance(mode, decision, outcome)


@app.get("/performance", summary="Agent performance memory — accuracy per mode")
def performance_get():
    return get_performance()


@app.get("/risk/state", summary="Current daily risk state — drawdown + budget remaining")
def risk_status():
    return get_risk_state()
