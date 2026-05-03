"""
OrderFlow Agent
Analyzes buying/selling pressure using signal, volatility, sentiment, and correlation.
No live order book — uses proxy signals that reflect real imbalance dynamics.
"""


def run_orderflow(market: dict, sentiment: dict, correlation: dict) -> dict:
    price     = market.get("xauusd", 0)
    volatility = market.get("volatility", 0)

    gold_bias   = sentiment.get("gold_bias", 0)      # -1 to +1
    usd_weak    = correlation.get("usd_weakness", 0)  # 0 or 1

    # Momentum proxy: bias × vol amplifies direction
    raw_delta = gold_bias + (usd_weak * 0.15) + (volatility * 0.1)
    raw_delta = max(-1.0, min(1.0, raw_delta))

    if raw_delta > 0.15:
        imbalance = "buyers"
        delta     = 1
    elif raw_delta < -0.15:
        imbalance = "sellers"
        delta     = -1
    else:
        imbalance = "neutral"
        delta     = 0

    # Absorption: high vol but weak signal → absorption pattern
    absorption = volatility > 0.6 and abs(gold_bias) < 0.15

    # OrderFlow score: 0–1
    score = round(0.5 + raw_delta * 0.4 + (0.05 if absorption else 0), 3)
    score = max(0.0, min(1.0, score))

    return {
        "delta":      delta,
        "raw_delta":  round(raw_delta, 3),
        "imbalance":  imbalance,
        "absorption": absorption,
        "score":      score,
        "label": (
            "Strong Buy Pressure" if delta == 1 and score > 0.65 else
            "Strong Sell Pressure" if delta == -1 and score < 0.35 else
            "Absorption Zone" if absorption else
            "Balanced Flow"
        ),
    }
