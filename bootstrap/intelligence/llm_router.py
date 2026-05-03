"""
LLM Router — Pool-Aware Multi-Model Analysis
============================================
Calls models from the active pool first (fastest + strongest, ranked).
Falls back to any alive registry source if the pool is empty.
Final fallback: keyword-based variants (zero hallucination).
"""

import sys
import os
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import requests
from utils import get_random_active, get_all_alive
from intelligence.model_pool import get_active_pool_urls

TIMEOUT = 4


def _active_models(k: int = 3) -> list[str]:
    pool = get_active_pool_urls()
    if pool:
        return pool[:k]
    alive = get_all_alive()
    return alive[:k]


def call_model(prompt: str) -> dict:
    models = _active_models(k=3)
    if not models:
        url = get_random_active()
        models = [url] if url else []

    for url in models:
        try:
            r = requests.post(url, json={"prompt": prompt}, timeout=TIMEOUT)
            r.raise_for_status()
            ct = r.headers.get("content-type", "")
            return r.json() if "application/json" in ct else {"text": r.text}
        except Exception:
            continue
    return {"error": "all models failed"}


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
        "impact":    result.get("impact", "low"),
        "summary":   result.get("summary", text[:120]),
    }


def multi_model_analysis(text: str) -> dict:
    models = _active_models(k=3)

    def _run_one(i: int) -> dict:
        if i < len(models):
            prompt = f"""Analyze this gold market news:
sentiment (bullish/bearish/neutral), impact (low/medium/high), one-line summary.
JSON keys: sentiment, impact, summary.
TEXT: {text}"""
            try:
                r = requests.post(models[i], json={"prompt": prompt}, timeout=TIMEOUT)
                r.raise_for_status()
                data = r.json()
                if "sentiment" in data:
                    return data
            except Exception:
                pass
        return _keyword_fallback_variant(text, variant=i)

    with ThreadPoolExecutor(max_workers=3) as pool:
        futures = [pool.submit(_run_one, i) for i in range(3)]
        results = [f.result() for f in futures]

    sentiments = [r.get("sentiment", "neutral") for r in results]
    impacts    = [r.get("impact", "low") for r in results]

    _order = {"bullish": 2, "bearish": 1, "neutral": 0}
    _imp   = {"high": 2, "medium": 1, "low": 0}

    bull = sentiments.count("bullish")
    bear = sentiments.count("bearish")
    neut = sentiments.count("neutral")

    if bull >= 2:
        consensus_sentiment = "bullish"
    elif bear >= 2:
        consensus_sentiment = "bearish"
    elif bull > bear:
        consensus_sentiment = "bullish"
    elif bear > bull:
        consensus_sentiment = "bearish"
    else:
        consensus_sentiment = "neutral"

    imp_scores  = [_imp.get(i, 0) for i in impacts]
    avg_imp     = sum(imp_scores) / len(imp_scores)
    consensus_impact = "high" if avg_imp >= 1.5 else "medium" if avg_imp >= 0.5 else "low"

    best = max(results, key=lambda r: _order.get(r.get("sentiment", "neutral"), 0))
    summary = best.get("summary", text[:120])

    return {
        "sentiment": consensus_sentiment,
        "impact":    consensus_impact,
        "summary":   summary,
        "consensus": {
            "bullish": bull,
            "bearish": bear,
            "neutral": neut,
            "models":  3,
        },
    }


def _keyword_fallback(text: str) -> dict:
    return _keyword_fallback_variant(text, variant=0)


def _keyword_fallback_variant(text: str, variant: int = 0) -> dict:
    lower = text.lower()

    bullish_sets = [
        ["rally", "surge", "rise", "gain", "war", "crisis", "cut", "safe haven", "inflation"],
        ["geopolit", "sanction", "recession", "uncertainty", "conflict", "gold rally", "risk off"],
        ["dollar weak", "fed cut", "rate cut", "gold surge", "haven", "tension"],
    ]
    bearish_sets = [
        ["drop", "fall", "decline", "hike", "strong dollar", "sell", "risk on"],
        ["hawkish", "dollar rally", "gold falls", "economic growth", "jobs beat"],
        ["rate hike", "gold sell", "gold decline", "growth", "recovery"],
    ]

    bkw = bullish_sets[variant % 3]
    rkw = bearish_sets[variant % 3]

    bull = sum(1 for k in bkw if k in lower)
    bear = sum(1 for k in rkw if k in lower)

    if bull > bear:
        sentiment = "bullish"
    elif bear > bull:
        sentiment = "bearish"
    else:
        sentiment = "neutral"

    impact = "high" if (bull + bear) >= 2 else "medium" if (bull + bear) == 1 else "low"

    return {
        "sentiment": sentiment,
        "impact":    impact,
        "summary":   text[:120],
    }
