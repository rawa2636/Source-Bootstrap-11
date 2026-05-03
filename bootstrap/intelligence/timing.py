"""
Pre-Move Timing Layer
Measures "energy accumulation" before a market move using three hidden signals:
  1. News Velocity  — acceleration in article flow
  2. Volatility Expansion — sudden change in volatility regime
  3. Sentiment Shift — abrupt mood change in news
"""

import time

# In-memory rolling window (last 20 pipeline runs)
_history: dict[str, list] = {
    "volatility":  [],
    "sentiment":   [],
    "news_count":  [],
    "timestamps":  [],
}

_MAX_POINTS = 20
_MIN_POINTS = 5


def update_history(market: dict, sentiment: dict, news_count: int) -> None:
    _history["volatility"].append(market.get("volatility", 0))
    _history["sentiment"].append(sentiment.get("gold_bias", 0))
    _history["news_count"].append(news_count)
    _history["timestamps"].append(time.time())

    for k in _history:
        _history[k] = _history[k][-_MAX_POINTS:]


def _velocity(series: list, window: int = 5) -> float:
    """Rate of change over the last `window` points."""
    if len(series) < window:
        return 0.0
    return series[-1] - series[-window]


def compute_timing() -> dict:
    n = len(_history["volatility"])

    if n < _MIN_POINTS:
        return {
            "state":       "BUILDING",
            "eta":         "warming up",
            "pressure":    0.0,
            "components":  {
                "news_velocity":      0.0,
                "volatility_expansion": 0.0,
                "sentiment_shift":    0.0,
            },
            "data_points": n,
        }

    vol_change    = abs(_velocity(_history["volatility"]))
    news_spike    = abs(_velocity(_history["news_count"]))
    sent_shift    = abs(_velocity(_history["sentiment"]))

    # Normalize each component 0-1
    vol_norm  = min(vol_change / 0.6, 1.0)
    news_norm = min(news_spike / 10.0, 1.0)
    sent_norm = min(sent_shift / 2.0, 1.0)

    # Weighted pressure score 0-1
    pressure = (
        vol_norm  * 0.40 +
        news_norm * 0.30 +
        sent_norm * 0.30
    )

    # Classify state
    if pressure > 0.65:
        state = "IMMINENT"
        eta   = "seconds to minutes"
    elif pressure > 0.30:
        state = "BUILDING"
        eta   = "minutes to hours"
    else:
        state = "CALM"
        eta   = "no catalyst detected"

    # Trend direction of the pressure (is it growing or fading?)
    if n >= 8:
        recent_vol  = abs(_velocity(_history["volatility"], 3))
        earlier_vol = abs(_velocity(_history["volatility"], 5))
        accelerating = recent_vol > earlier_vol
    else:
        accelerating = False

    return {
        "state":        state,
        "eta":          eta,
        "pressure":     round(pressure, 4),
        "accelerating": accelerating,
        "components": {
            "news_velocity":        round(news_norm, 4),
            "volatility_expansion": round(vol_norm, 4),
            "sentiment_shift":      round(sent_norm, 4),
        },
        "data_points": n,
    }
