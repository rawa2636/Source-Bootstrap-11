import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import requests
from utils import get_random_active

TIMEOUT = 5


def call_model(prompt: str) -> dict:
    url = get_random_active()
    if not url:
        return {"error": "no active source"}

    try:
        r = requests.post(
            url,
            json={"prompt": prompt},
            timeout=TIMEOUT,
        )
        r.raise_for_status()
        return r.json()
    except Exception:
        return {"error": "model unavailable"}


def analyze_with_llm(text: str) -> dict:
    prompt = f"""Analyze this news for gold (XAUUSD):
- sentiment (bullish/bearish/neutral)
- impact level (low/medium/high)
- summary (one sentence)

Respond as JSON with keys: sentiment, impact, summary.

TEXT:
{text}
"""
    result = call_model(prompt)

    if "error" in result:
        return _keyword_fallback(text)

    return {
        "sentiment": result.get("sentiment", "neutral"),
        "impact": result.get("impact", "low"),
        "summary": result.get("summary", text[:120]),
    }


def _keyword_fallback(text: str) -> dict:
    lower = text.lower()
    bullish_kw = ["rally", "surge", "rise", "gain", "war", "crisis", "cut", "safe haven", "inflation"]
    bearish_kw = ["drop", "fall", "decline", "hike", "strong dollar", "sell", "risk on"]

    bull = sum(1 for k in bullish_kw if k in lower)
    bear = sum(1 for k in bearish_kw if k in lower)

    if bull > bear:
        sentiment = "bullish"
    elif bear > bull:
        sentiment = "bearish"
    else:
        sentiment = "neutral"

    impact = "high" if (bull + bear) >= 2 else "medium" if (bull + bear) == 1 else "low"

    return {
        "sentiment": sentiment,
        "impact": impact,
        "summary": text[:120],
    }
