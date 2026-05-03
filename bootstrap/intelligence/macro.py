"""
Macro Agent
Assesses global macro environment using:
  - USD strength proxy (DXY inverse)
  - Risk-on/off sentiment
  - Volatility regime
  - News catalyst count
"""


def run_macro(sentiment: dict, correlation: dict, market: dict, news: list) -> dict:
    usd_weak    = correlation.get("usd_weakness", 0)
    gold_bias   = sentiment.get("gold_bias", 0)
    volatility  = market.get("volatility", 0)
    bull_count  = sum(1 for n in news if n.get("sentiment") == "bullish")
    bear_count  = sum(1 for n in news if n.get("sentiment") == "bearish")
    total_news  = len(news) or 1

    # ── Macro score ──
    macro_score = 0.5

    # USD weakness → gold bullish
    macro_score += usd_weak * 0.15

    # News catalyst weight
    news_catalyst = (bull_count - bear_count) / total_news
    macro_score += news_catalyst * 0.15

    # Sentiment alignment
    macro_score += gold_bias * 0.10

    # Volatility regime
    if volatility > 0.7:
        macro_score -= 0.05   # extreme vol = uncertainty
    elif 0.3 < volatility <= 0.6:
        macro_score += 0.05   # moderate vol = trend

    macro_score = round(max(0.0, min(1.0, macro_score)), 3)

    if macro_score > 0.60:
        bias = "bullish"
    elif macro_score < 0.40:
        bias = "bearish"
    else:
        bias = "neutral"

    return {
        "macro_score": macro_score,
        "bias":        bias,
        "usd_context": "weak" if usd_weak else "strong",
        "volatility_regime": (
            "high" if volatility > 0.7 else
            "moderate" if volatility > 0.3 else "low"
        ),
        "news_catalyst": round(news_catalyst, 3),
        "label": (
            "Risk-On / Gold Supportive" if bias == "bullish" else
            "Risk-Off / Gold Headwinds" if bias == "bearish" else
            "Macro Neutral"
        ),
    }
