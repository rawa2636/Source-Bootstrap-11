from intelligence.news_fetcher import fetch_news
from intelligence.market_fetcher import fetch_market
from intelligence.sentiment import analyze_sentiment
from intelligence.correlation import analyze_correlation
from intelligence.predictor import predict


def run_intelligence() -> dict:
    news = fetch_news()
    market = fetch_market()
    sentiment = analyze_sentiment(news)
    correlation = analyze_correlation(market)
    signal = predict(news, market, sentiment, correlation)

    return {
        "market": market,
        "news_count": len(news),
        "sentiment": sentiment,
        "correlation": correlation,
        "signal": signal,
    }
