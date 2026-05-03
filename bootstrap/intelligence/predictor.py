"""
Predictive fusion engine for XAUUSD.

Fully deterministic signal with symmetric thresholds (±0.35),
real ATR-sized SL/TP, and a `range_source` flag for auditability.
"""

from intelligence.memory import load_memory, get_accuracy
from intelligence import price_history
from intelligence.macro_data import fetch_gold_ohlc, compute_atr_pct

FALLBACK_DAILY_RANGE_PCT = 0.0085

BUY_THRESHOLD = 0.35
SELL_THRESHOLD = -0.35

W_YIELDS  = 0.12
W_RISK    = 0.10
W_COT     = 0.08


def _daily_range(price: float) -> tuple[float, str]:
    ohlc = fetch_gold_ohlc(60)
    if ohlc:
        atr = compute_atr_pct(ohlc, period=14)
        if atr is not None and atr > 0:
            return price * max(atr, 0.0015), "ohlc_atr14"

    tick_atr = price_history.atr_pct(window=30)
    if tick_atr is not None and tick_atr > 0:
        return price * max(tick_atr, 0.0015), "tick_atr"

    return price * FALLBACK_DAILY_RANGE_PCT, "fallback"


def _macro_score(correlation: dict, cot: dict | None) -> tuple[float, list[str]]:
    contributions = []
    score = 0.0

    ys = correlation.get("yield_signal")
    yss = correlation.get("yield_signal_strength", 0.0) or 0.0
    if ys == "BULLISH_GOLD":
        score += W_YIELDS * yss
        contributions.append(f"10Y yield falling ({yss:.2f}) — bullish gold tailwind")
    elif ys == "BEARISH_GOLD":
        score -= W_YIELDS * yss
        contributions.append(f"10Y yield rising ({yss:.2f}) — bearish gold headwind")

    rr = correlation.get("risk_regime")
    rrs = correlation.get("risk_regime_strength", 0.0) or 0.0
    if rr == "RISK_OFF":
        score += W_RISK * rrs
        contributions.append(f"VIX risk-off ({rrs:.2f}) — safe-haven bid")
    elif rr == "RISK_ON":
        score -= W_RISK * rrs
        contributions.append(f"VIX risk-on ({rrs:.2f}) — safe-haven outflow")

    if cot:
        tilt = cot.get("speculator_tilt")
        ts = cot.get("speculator_tilt_strength", 0.0) or 0.0
        if tilt == "EXTREME_LONG":
            score -= W_COT * ts
            contributions.append(f"COT specs crowded long ({ts:.2f}) — reversal risk")
        elif tilt == "EXTREME_SHORT":
            score += W_COT * ts
            contributions.append(f"COT specs crowded short ({ts:.2f}) — squeeze potential")
        elif tilt == "NET_LONG":
            score += W_COT * ts * 0.4
            contributions.append("COT specs moderately long — trend support")
        elif tilt == "NET_SHORT":
            score -= W_COT * ts * 0.4
            contributions.append("COT specs net short — capitulation watch")

    return score, contributions


def _explain(direction: str, score: float, sentiment: dict, correlation: dict, news: list, macro_drivers: list[str]) -> list[str]:
    drivers = []
    nc = len(news)
    bull_count = sum(1 for n in news if n.get("sentiment") == "bullish")
    bear_count = sum(1 for n in news if n.get("sentiment") == "bearish")
    high_impact = sum(1 for n in news if n.get("impact") == "high")

    if direction == "BUY":
        if sentiment["label"] == "bullish":
            drivers.append(f"Bullish sentiment dominant — {bull_count} of {nc} articles bullish")
        if correlation["usd_weakness"] == 1:
            drivers.append("USD weakness detected — direct gold tailwind")
        if correlation.get("price_momentum", 0) > 0:
            drivers.append("Price momentum above key structural threshold")
        if high_impact > 0:
            drivers.append(f"{high_impact} high-impact event(s) amplifying upward pressure")
        if nc > 10:
            drivers.append(f"Elevated information flow — {nc} articles processed")
        if score > 0.7:
            drivers.append("Strong conviction — multi-factor alignment")

    elif direction == "SELL":
        if sentiment["label"] == "bearish":
            drivers.append(f"Bearish pressure building — {bear_count} of {nc} articles bearish")
        if correlation["usd_weakness"] == 0:
            drivers.append("Dollar strength acting as gold headwind")
        if correlation.get("price_momentum", 0) < 0:
            drivers.append("Price momentum below structural support")
        if high_impact > 0:
            drivers.append(f"{high_impact} high-impact event(s) accelerating downside risk")
        if score < -0.5:
            drivers.append("Strong bearish conviction across all models")

    else:
        if abs(score) < 0.1:
            drivers.append("Insufficient directional conviction — awaiting catalyst")
        if sentiment["label"] == "neutral":
            drivers.append("News sentiment balanced — no clear bias")
        if nc < 5:
            drivers.append("Low information flow — limited data for signal")
        else:
            drivers.append(f"Mixed signals across {nc} articles")

    drivers.extend(macro_drivers)
    return drivers


def predict(
    news: list[dict],
    market: dict,
    sentiment: dict,
    correlation: dict,
    cot: dict | None = None,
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

    macro_score, macro_drivers = _macro_score(correlation, cot)
    score += macro_score

    score = max(-1.0, min(1.0, score))

    if score > BUY_THRESHOLD:
        direction = "BUY"
        confidence = round((score + 1) / 2, 2)
    elif score < SELL_THRESHOLD:
        direction = "SELL"
        confidence = round((1 - score) / 2, 2)
    else:
        direction = "WAIT"
        confidence = round(0.5 - abs(score) * 0.3, 2)

    daily_range, range_source = _daily_range(price) if price > 0 else (0.0, "no_price")
    entry = price

    if direction == "BUY":
        sl  = round(price - daily_range * 0.55, 2)
        tp1 = round(price + daily_range * 0.80, 2)
        tp2 = round(price + daily_range * 1.30, 2)
        tp3 = round(price + daily_range * 2.00, 2)
        rr  = round((tp1 - price) / (price - sl), 2) if price - sl > 0 else 0
    elif direction == "SELL":
        sl  = round(price + daily_range * 0.55, 2)
        tp1 = round(price - daily_range * 0.80, 2)
        tp2 = round(price - daily_range * 1.30, 2)
        tp3 = round(price - daily_range * 2.00, 2)
        rr  = round((price - tp1) / (sl - price), 2) if sl - price > 0 else 0
    else:
        sl = tp1 = tp2 = tp3 = rr = None

    drivers = _explain(direction, score, sentiment, correlation, news, macro_drivers)

    return {
        "direction": direction,
        "confidence": confidence,
        "score": round(score, 4),
        "entry": round(entry, 2),
        "stop_loss": sl,
        "take_profit_1": tp1,
        "take_profit_2": tp2,
        "take_profit_3": tp3,
        "risk_reward": rr,
        "daily_range_est": round(daily_range, 2),
        "range_source": range_source,
        "drivers": drivers,
        "accuracy": get_accuracy(),
        "weights": w,
    }
