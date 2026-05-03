from intelligence.news_fetcher import fetch_news, enrich_news
from intelligence.market_fetcher import fetch_market
from intelligence.sentiment import analyze_sentiment
from intelligence.correlation import analyze_correlation
from intelligence.predictor import predict
from intelligence.levels import calculate_levels
from intelligence.timing import update_history, compute_timing
from intelligence.trap_detector import detect_traps
from intelligence.strict_analyzer import detect_divergence
from intelligence.zones import compute_zones
from intelligence.macro_data import macro_snapshot
from intelligence.cot_data import fetch_gold_cot


def run_intelligence() -> dict:
    raw_news = fetch_news()
    news     = enrich_news(raw_news)
    market   = fetch_market()
    levels   = calculate_levels(market["xauusd"]) if market["xauusd"] > 0 else {}
    sentiment   = analyze_sentiment(news)
    correlation = analyze_correlation(market)

    macro = macro_snapshot()
    cot   = fetch_gold_cot()

    signal = predict(news, market, sentiment, correlation, cot=cot)

    update_history(market, sentiment, len(news))
    timing = compute_timing()

    traps = detect_traps(
        price=market["xauusd"],
        levels=levels,
        market=market,
        sentiment=sentiment,
        signal=signal,
    )

    signal["zones"] = compute_zones(
        signal=signal, market=market, traps=traps,
        timing=timing, sentiment=sentiment, correlation=correlation,
    )

    divergence = detect_divergence(news)

    return {
        "market":      market,
        "levels":      levels,
        "news_count":  len(news),
        "news":        news,
        "sentiment":   sentiment,
        "correlation": correlation,
        "signal":      signal,
        "timing":      timing,
        "traps":       traps,
        "divergence":  divergence,
        "macro":       macro,
        "cot":         cot,
    }
