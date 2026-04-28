from intelligence.news_fetcher import fetch_news, enrich_news
from intelligence.market_fetcher import fetch_market
from intelligence.sentiment import analyze_sentiment
from intelligence.correlation import analyze_correlation
from intelligence.predictor import predict
from intelligence.levels import calculate_levels


def run_intelligence() -> dict:
    raw_news = fetch_news()
    news     = enrich_news(raw_news)
    market   = fetch_market()
    levels   = calculate_levels(market["xauusd"]) if market["xauusd"] > 0 else {}
    sentiment   = analyze_sentiment(news)
    correlation = analyze_correlation(market)
    signal      = predict(news, market, sentiment, correlation)

    return {
        "market":      market,
        "levels":      levels,
        "news_count":  len(news),
        "news":        news,
        "sentiment":   sentiment,
        "correlation": correlation,
        "signal":      signal,
    }
