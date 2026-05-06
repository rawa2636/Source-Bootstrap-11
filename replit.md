# Workspace

## Overview

pnpm workspace monorepo using TypeScript, plus a standalone Python FastAPI bootstrap service.

## Stack

- **Monorepo tool**: pnpm workspaces
- **Node.js version**: 24
- **Package manager**: pnpm
- **TypeScript version**: 5.9
- **API framework**: Express 5
- **Database**: PostgreSQL + Drizzle ORM
- **Validation**: Zod (`zod/v4`), `drizzle-zod`
- **API codegen**: Orval (from OpenAPI spec)
- **Build**: esbuild (CJS bundle)

## Bootstrap Service (`bootstrap/`) — v3.5.0

A standalone Python 3.11 + FastAPI service — full AI-powered XAUUSD gold intelligence platform with zero-hallucination pipeline, WebSocket broadcast, real macro data, COT, backtester, mode manager, and trap detector.

### Core Files

| File | Purpose |
|---|---|
| `main.py` | FastAPI v3.5.0 app — all endpoints, lifespan, WebSocket /live |
| `atomic_json.py` | fcntl + threading-safe JSON read/write for all persistence |
| `broadcast.py` | WebSocket fan-out broadcaster (10s interval) |
| `scheduler.py` | APScheduler — health sweep 5min, registry refresh 1h, model pool daily/6h |
| `registry.py` | Source registry persistence using atomic_json |
| `repo_loader.py` | Fetches AI source URLs from zukixa/cool-ai-stuff README |
| `health.py` | URL liveness check |
| `failover.py` | Primary → backup failover logic |
| `utils.py` | `get_random_active()`, `get_all_alive()` helpers |
| `logging_config.py` | Structured JSON logging, singleton logger |
| `requirements.txt` | Python deps: fastapi, uvicorn, aiohttp, apscheduler, feedparser, aiofiles |

### Intelligence Layer (`bootstrap/intelligence/`)

| File | Purpose |
|---|---|
| `orchestrator.py` | Unified `run_intelligence()` entry point — full pipeline |
| `market_fetcher.py` | Live XAUUSD price: metals.live → gold-api.com failover |
| `news_fetcher.py` | RSS news from Google News + Yahoo Finance + Bootstrap sources |
| `sentiment.py` | Keyword-based bullish/bearish gold sentiment scoring |
| `correlation.py` | USD weakness + price momentum + volatility regime detection |
| `predictor.py` | Weighted multi-factor signal: score ∈ [-1, 1] → BUY/SELL/WAIT |
| `levels.py` | Pivot/R/S/Fibonacci/psych levels + liquidity zone classification |
| `zones.py` | Entry/TP zone confidence from liquidity zones |
| `timing.py` | Pre-move timing layer: CALM → BUILDING → IMMINENT state machine |
| `macro_data.py` | Real Yahoo Finance: gold OHLC, VIX, 10Y yield, DXY |
| `cot_data.py` | Real CFTC COT data — speculator net positioning for gold futures |
| `historical_data.py` | 2Y aligned dataset (gold + DXY + VIX + yields) for backtester |
| `backtester.py` | Walk-forward backtest with factor attribution (no look-ahead) |
| `mode_manager.py` | Mode system: LONG / DAILY / MID / SCALP + auto-suggest |
| `model_pool.py` | Dynamic AI model pool — tests, scores, selects top-3 endpoints |
| `trap_detector.py` | Stop hunt / fake move / liquidity vacuum detection |
| `llm_router.py` | Routes prompts to best available model from pool |
| `memory.py` | Signal history, accuracy tracking, feedback loop |
| `strict_analyzer.py` | Zero-hallucination validator + divergence detector |
| `price_history.py` | Rolling price buffer — realized vol, ATR%, momentum% |
| `scraper.py` | HTML content scraper helper |

### Architecture (v3.5.0)

```
Registry + Model Pool (Bootstrap AI Sources)
             ↓
Real Data Ingestion:
  News (RSS 130+ articles) + Live Price + Macro (Yahoo Finance) + COT (CFTC)
             ↓
Intelligence Pipeline:
  Sentiment → Correlation → Levels → Zones → Timing → Trap Detector
             ↓
Signal Engine (zero-hallucination strict analyzer)
  BUY / SELL / WAIT  |  Entry, SL, TP1, RR
             ↓
WebSocket Broadcast (/live) + REST API + v3.5.0 Dashboard UI
```

### Endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | `/` | v3.5.0 Dashboard UI |
| GET | `/intelligence` | Full unified pipeline result |
| GET | `/macro` | Real macro data: gold OHLC, VIX, yields, DXY |
| GET | `/cot` | CFTC COT report — speculator net positioning |
| GET | `/mode` | List all modes + active mode config |
| POST | `/mode/{name}` | Set active trading mode |
| GET | `/mode/auto` | Auto-suggest mode from live macro conditions |
| GET | `/backtest` | Walk-forward backtest (`?mode=DAILY&rng=2y&horizon=10`) |
| GET | `/backtest/attribution` | Factor attribution ablation study |
| GET | `/models/pool` | Top-3 active model endpoints from pool |
| POST | `/models/refresh` | Force model pool re-test |
| WS | `/live` | WebSocket — live signal broadcast every 10s |
| GET | `/live/stats` | Broadcaster stats (subscribers, tick count, age) |
| GET | `/api/health` | Service health check |
| GET | `/source` | Random active source URL |
| GET | `/sources/alive` | All alive sources |
| GET | `/registry` | Full registry dump |
| GET | `/registry/stats` | Registry stats |
| POST | `/feedback` | Signal feedback for accuracy tracking |

### Data Files

| File | Purpose |
|---|---|
| `data/registry.json` | Persisted source registry |
| `data/cot_cache.json` | CFTC COT data cache |
| `data/historical_cache.json` | 2Y aligned OHLCV cache |
| `data/macro_cache.json` | Macro snapshot cache |
| `data/mode_state.json` | Active mode persistence |
| `data/model_pool.json` | Top-3 model pool persistence |

### Frontend (`bootstrap/frontend/`)

- `index.html` — Full v3.5.0 dashboard: live signal, timing layer, COT panel, trap detector, zones, news feed, backtest card, mode selector, WS connection indicator
- `style.css` — Dark terminal theme, responsive
- `app.js` — WebSocket client, mode switching, adaptive UI, backtest card, all panels

### Workflow

- **Bootstrap API** — `cd bootstrap && PORT=5000 bash start.sh` (يعمل على port 5000 في Replit)

### Puter Hybrid Storage (`bootstrap/services/puter_storage.py`)

- `puter_write(path, data)` — يكتب إلى Puter مع كاش محلي + fallback إلى ملفات JSON
- `puter_read(path)` — يقرأ مع TTL cache = 5 ثواني
- `puter_append(path, data)` — يضيف للتاريخ (max 200 إدخال)
- `maybe_save_state(decision)` — يحفظ فقط عند تغيير القرار أو كل 5 ثواني
- Fallback directory: `bootstrap/data/puter_fallback/`
- Retry: 3 محاولات، timeout=3s، delay=0.5s
- النظام يعمل حتى عند عدم توفر Puter

## Key Commands

- `pnpm run typecheck` — full typecheck across all packages
- `pnpm run build` — typecheck + build all packages
- `pnpm --filter @workspace/api-spec run codegen` — regenerate API hooks and Zod schemas from OpenAPI spec
- `pnpm --filter @workspace/db run push` — push DB schema changes (dev only)
- `pnpm --filter @workspace/api-server run dev` — run API server locally

See the `pnpm-workspace` skill for workspace structure, TypeScript setup, and package details.
