from intelligence.memory import load_memory


def predict(
    news: list[dict],
    market: dict,
    sentiment: dict,
    correlation: dict,
) -> dict:
    mem = load_memory()
    w = mem["weights"]
    price = market.get("xauusd", 0)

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

    daily_range = price * 0.0085
    entry = price

    if direction == "BUY":
        sl  = round(price - daily_range * 0.55, 2)
        tp1 = round(price + daily_range * 0.80, 2)
        tp2 = round(price + daily_range * 1.60, 2)
        tp3 = round(price + daily_range * 2.50, 2)
    elif direction == "SELL":
        sl  = round(price + daily_range * 0.55, 2)
        tp1 = round(price - daily_range * 0.80, 2)
        tp2 = round(price - daily_range * 1.60, 2)
        tp3 = round(price - daily_range * 2.50, 2)
    else:
        sl = tp1 = tp2 = tp3 = None

    rr = None
    if sl and tp1 and price > 0:
        risk   = abs(price - sl)
        reward = abs(tp1 - price)
        rr = round(reward / risk, 2) if risk > 0 else None

    return {
        "score":        round(score, 4),
        "direction":    direction,
        "confidence":   confidence,
        "price":        price,
        "entry":        entry,
        "stop_loss":    sl,
        "take_profit":  [tp1, tp2, tp3],
        "risk_reward":  rr,
        "weights_used": w,
    }
