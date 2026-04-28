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

## Bootstrap Service (`bootstrap/`)

A standalone Python 3.11 + FastAPI service that loads AI source URLs from the `zebbern/no-cost-ai` GitHub README, builds a registry with primary/backup failover, and runs background health checks.

### Files

- `bootstrap/main.py` — FastAPI app, lifespan startup, all endpoints
- `bootstrap/repo_loader.py` — Fetches and parses URLs from GitHub README
- `bootstrap/registry.py` — JSON registry persistence (`data/registry.json`)
- `bootstrap/health.py` — URL liveness check
- `bootstrap/failover.py` — Primary → backup failover logic
- `bootstrap/scheduler.py` — APScheduler jobs (refresh hourly, health sweep every 30s)
- `bootstrap/utils.py` — `get_random_active()`, `get_all_alive()` helpers
- `bootstrap/requirements.txt` — Python dependencies

### Intelligence Layer (`bootstrap/intelligence/`)

| File | Purpose |
|---|---|
| `news_fetcher.py` | RSS news from Google News + Yahoo Finance + dynamic Bootstrap source |
| `market_fetcher.py` | Live XAUUSD price via metals.live → gold-api.com failover |
| `sentiment.py` | Keyword-based bullish/bearish gold sentiment scoring |
| `correlation.py` | USD weakness + price momentum + volatility regime |
| `predictor.py` | Weighted multi-factor signal: score ∈ [-1, 1] → BUY / SELL / HOLD |
| `orchestrator.py` | Runs the full pipeline and returns unified result |

### Architecture

```
Bootstrap (Sources + Failover)
        ↓
Data Ingestion (News + Market)
        ↓
AI Intelligence (Sentiment + Correlation)
        ↓
Predictive Fusion (XAUUSD Signal)
        ↓
REST API
```

### Endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | `/` | Health check |
| GET | `/source` | Random active source URL |
| GET | `/sources/alive` | All currently alive sources |
| GET | `/registry` | Full registry dump |
| GET | `/registry/stats` | Counts: total / alive / dead / unknown |
| GET | `/intelligence` | Full pipeline: market + news + signal |

### Workflow

- **Bootstrap API** — `uvicorn main:app --host 0.0.0.0 --port 8000 --reload` (console output)

## Key Commands

- `pnpm run typecheck` — full typecheck across all packages
- `pnpm run build` — typecheck + build all packages
- `pnpm --filter @workspace/api-spec run codegen` — regenerate API hooks and Zod schemas from OpenAPI spec
- `pnpm --filter @workspace/db run push` — push DB schema changes (dev only)
- `pnpm --filter @workspace/api-server run dev` — run API server locally

See the `pnpm-workspace` skill for workspace structure, TypeScript setup, and package details.
