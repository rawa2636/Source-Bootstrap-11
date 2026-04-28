import math


def calculate_levels(price: float) -> dict:
    daily_range = price * 0.0085

    h = price + daily_range * 0.62
    l = price - daily_range * 0.38
    c = price

    P  = (h + l + c) / 3
    R1 = 2 * P - l
    R2 = P + (h - l)
    R3 = h + 2 * (P - l)
    S1 = 2 * P - h
    S2 = P - (h - l)
    S3 = l - 2 * (h - P)

    fib_high = price + daily_range * 1.2
    fib_low  = price - daily_range * 1.2
    fib_range = fib_high - fib_low

    fibs = {
        "0.236": round(fib_high - fib_range * 0.236, 2),
        "0.382": round(fib_high - fib_range * 0.382, 2),
        "0.500": round(fib_high - fib_range * 0.500, 2),
        "0.618": round(fib_high - fib_range * 0.618, 2),
        "0.786": round(fib_high - fib_range * 0.786, 2),
    }

    base50 = round(price / 50) * 50
    psych_levels = sorted(set([
        base50 - 150, base50 - 100, base50 - 50,
        base50, base50 + 50, base50 + 100, base50 + 150
    ]))

    liquidity_zones = []
    for level, label, strength, side in [
        (R3, "R3 — Weekly Resistance", "extreme", "resistance"),
        (R2, "R2 — Strong Resistance", "high",    "resistance"),
        (R1, "R1 — Key Resistance",    "medium",  "resistance"),
        (P,  "Pivot Point",            "pivot",   "pivot"),
        (S1, "S1 — Key Support",       "medium",  "support"),
        (S2, "S2 — Strong Support",    "high",    "support"),
        (S3, "S3 — Weekly Support",    "extreme", "support"),
    ]:
        liquidity_zones.append({
            "level": round(level, 2),
            "label": label,
            "strength": strength,
            "side": side,
            "distance_pct": round((level - price) / price * 100, 3),
        })

    return {
        "pivot": round(P, 2),
        "resistance": [round(R1, 2), round(R2, 2), round(R3, 2)],
        "support":    [round(S1, 2), round(S2, 2), round(S3, 2)],
        "fibonacci":  fibs,
        "psych_levels": psych_levels,
        "liquidity_zones": liquidity_zones,
        "daily_range_est": round(daily_range, 2),
    }
