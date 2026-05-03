"""
Sentiment analyzer — keyword-based, zero hallucination.
"""

BULLISH_GOLD = [
    "war", "crisis", "inflation", "geopolit", "sanction", "recession",
    "fed cut", "rate cut", "dollar weak", "uncertainty", "conflict",
    "gold rally", "gold surge", "safe haven", "risk off",
]

BEARISH_GOLD = [
    "rate hike", "hawkish", "strong dollar", "dollar rally", "risk on",
    "gold drops", "gold falls", "gold decline", "gold sell",
    "economic growth", "jobs report beat",
]


def analyze_sentiment(news: list[dict]) -> dict:
    score = 0

    for item in news:
        text = (item.get("title", "") + " " + item.get("content", "")).lower()
        for keyword in BULLISH_GOLD:
            if keyword in text:
                score += 1
        for keyword in BEARISH_GOLD:
            if keyword in text:
                score -= 1

    if score > 3:
        bias = 1
        label = "bullish"
    elif score < -3:
        bias = -1
        label = "bearish"
    else:
        bias = 0
        label = "neutral"

    return {
        "gold_bias": bias,
        "label": label,
        "raw_score": score,
    }
