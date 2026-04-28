def analyze_correlation(market: dict) -> dict:
    volatility = market.get("volatility", 0)
    price = market.get("xauusd", 0)

    usd_weakness = 1 if volatility > 0.5 else 0

    momentum = 0
    if price > 2400:
        momentum = 1
    elif price > 2200:
        momentum = 0
    else:
        momentum = -1

    return {
        "usd_weakness": usd_weakness,
        "price_momentum": momentum,
        "volatility_regime": "high" if volatility > 0.6 else "low",
    }
