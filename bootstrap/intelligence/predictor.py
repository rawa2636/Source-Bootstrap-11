def predict(
    news: list[dict],
    market: dict,
    sentiment: dict,
    correlation: dict,
) -> dict:
    score = 0.0

    score += sentiment["gold_bias"] * 0.35

    score += correlation["usd_weakness"] * 0.25

    score += correlation["price_momentum"] * 0.20

    if len(news) > 10:
        score += 0.10

    volatility = market.get("volatility", 0)
    if volatility > 0.6:
        score += 0.10

    score = max(-1.0, min(1.0, score))

    if score > 0.2:
        direction = "BUY"
        confidence = round((score + 1) / 2, 2)
    elif score < -0.2:
        direction = "SELL"
        confidence = round((1 - score) / 2, 2)
    else:
        direction = "HOLD"
        confidence = round(0.5 - abs(score), 2)

    return {
        "score": round(score, 4),
        "direction": direction,
        "confidence": confidence,
        "price": market.get("xauusd", 0),
    }
