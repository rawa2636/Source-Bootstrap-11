from intelligence.memory import load_memory


def predict(
    news: list[dict],
    market: dict,
    sentiment: dict,
    correlation: dict,
) -> dict:
    mem = load_memory()
    w = mem["weights"]

    score = 0.0

    score += len(news) * w["news"] * 0.01

    score += market.get("volatility", 0) * w["market"]

    score += sentiment["gold_bias"] * w["sentiment"]

    score += correlation["usd_weakness"] * 0.20

    score += correlation.get("price_momentum", 0) * 0.10

    score = max(-1.0, min(1.0, score))

    if score > 0.5:
        direction = "BUY"
        confidence = round((score + 1) / 2, 2)
    elif score < -0.2:
        direction = "SELL"
        confidence = round((1 - score) / 2, 2)
    else:
        direction = "WAIT"
        confidence = round(0.5 - abs(score) * 0.3, 2)

    return {
        "score": round(score, 4),
        "direction": direction,
        "confidence": confidence,
        "price": market.get("xauusd", 0),
        "weights_used": w,
    }
