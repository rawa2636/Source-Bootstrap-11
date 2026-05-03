"""
Unified Brain Orchestrator
All agents share a single data context and feed into each other.
Data flow:
  Fetch → Analysis → Agents (OrderFlow / Trap / Macro)
        → Fusion → Risk → Execution → Unified Response
"""

from intelligence.news_fetcher   import fetch_news, enrich_news
from intelligence.market_fetcher import fetch_market
from intelligence.sentiment      import analyze_sentiment
from intelligence.correlation    import analyze_correlation
from intelligence.levels         import calculate_levels
from intelligence.orderflow      import run_orderflow
from intelligence.trap           import run_trap
from intelligence.macro          import run_macro
from intelligence.fusion         import fuse
from intelligence.risk           import compute_risk
from intelligence.execution      import simulate_execution
from intelligence.memory         import load_memory


def _base_signal(news: list, market: dict, sentiment: dict, correlation: dict) -> tuple[float, str]:
    """Lightweight preliminary signal before fusion."""
    mem = load_memory()
    w   = mem.get("weights", {"news": 0.30, "market": 0.30, "sentiment": 0.40})
    price = market.get("xauusd", 0)

    score = 0.0
    score += len(news) * w["news"] * 0.01
    score += market.get("volatility", 0) * w["market"]
    score += sentiment.get("gold_bias", 0) * w["sentiment"]
    score += correlation.get("usd_weakness", 0) * 0.20
    score += correlation.get("price_momentum", 0) * 0.10
    score = max(-1.0, min(1.0, score))

    if score > 0.45:
        return round((score + 1) / 2, 4), "BUY"
    elif score < -0.15:
        return round((1 - score) / 2, 4), "SELL"
    else:
        return round(0.5 - abs(score) * 0.3, 4), "WAIT"


def run_intelligence() -> dict:
    # ── 1. Fetch all data ──────────────────────────────────────────
    raw_news = fetch_news()
    news     = enrich_news(raw_news)
    market   = fetch_market()
    price    = market.get("xauusd", 0)
    levels   = calculate_levels(price) if price > 0 else {}

    # ── 2. Cross-domain analysis ───────────────────────────────────
    sentiment   = analyze_sentiment(news)
    correlation = analyze_correlation(market)

    # ── 3. Agent layer (shared context) ───────────────────────────
    orderflow = run_orderflow(market, sentiment, correlation)
    trap      = run_trap(market, levels, sentiment, orderflow)
    macro     = run_macro(sentiment, correlation, market, news)

    # ── 4. Preliminary base signal ────────────────────────────────
    base_conf, base_dir = _base_signal(news, market, sentiment, correlation)

    # Data staleness penalty
    penalty = 0.0
    if price <= 0:
        penalty += 0.4

    # ── 5. Fusion — unified brain decision ────────────────────────
    fusion = fuse(base_conf, base_dir, orderflow, trap, macro, penalty)

    # ── 6. Risk management ────────────────────────────────────────
    risk = compute_risk(fusion["confidence"], trap["trap_score"])

    # ── 7. Execution layer ────────────────────────────────────────
    execution = simulate_execution(fusion["action"], risk, price, levels)

    # ── 8. Build unified response ─────────────────────────────────
    return {
        "market":     market,
        "levels":     levels,
        "news_count": len(news),
        "news":       news,
        "sentiment":  sentiment,
        "correlation": correlation,

        # Agent outputs (visible on dashboard)
        "agents": {
            "orderflow": orderflow,
            "trap":      trap,
            "macro":     macro,
        },

        # Unified brain signal (backwards-compatible with frontend)
        "signal": {
            "direction":   fusion["action"],
            "action":      fusion["action"],
            "confidence":  fusion["confidence"],
            "score":       round(fusion["confidence"] * 2 - 1, 4),
            "price":       price,
            "entry":       execution.get("entry"),
            "stop_loss":   execution.get("stop_loss"),
            "take_profit": execution.get("take_profit", []),
            "risk_reward": execution.get("risk_reward"),
            "reasons":     fusion["reasons"],
            "component_scores": fusion["component_scores"],
            "weights_used": load_memory().get("weights", {}),
        },

        "risk":      risk,
        "execution": execution,
    }
