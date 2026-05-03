"""
Strict Intelligence Analyzer — Zero Hallucination | Zero Creativity
====================================================================
PROTOCOL RULES:
  1. Every signal MUST be backed by an actual sentence extracted from source text.
  2. Summaries are EXTRACTED sentences — never generated or invented.
  3. If no pattern matches → neutral / low — never guess.
  4. Divergence is computed from real signal counts across sources.
  5. Each signal carries its evidence quote for full auditability.

This module NEVER produces text that wasn't already in the source material.
"""

import re
from typing import TypedDict


# ── Signal Pattern Library ─────────────────────────────────────────────────────
# Each tuple: (regex_pattern, direction, weight)
# weight: 1=normal, 2=strong, 3=high-confidence institutional signal

BULLISH_PATTERNS: list[tuple[str, int]] = [
    # Fed / rates
    (r"rate cut[s]?", 2),
    (r"\bdovish\b", 2),
    (r"fed pivot", 3),
    (r"lower interest rate", 2),
    (r"easing monetary policy", 2),
    (r"rate reduct", 2),
    (r"quantitative easing", 2),
    # Dollar weakness
    (r"dollar weaken", 2),
    (r"dxy (falls?|drops?|declines?|tumbles?)", 2),
    (r"dollar under pressure", 2),
    (r"dollar sell.?off", 2),
    (r"weak.{0,10}dollar", 2),
    # Safe haven
    (r"safe.?haven (demand|buying|flow|bid)", 3),
    (r"flight to (safety|quality|gold)", 3),
    (r"risk.?off", 2),
    # Central bank buying
    (r"central bank[s]?.{0,30}(buy|buying|purchase|accumulate)", 3),
    (r"reserve (add|purchase|buy).{0,20}gold", 3),
    (r"gold reserve[s]? (increase|expand|grow)", 3),
    # ETF / inflows
    (r"gold etf (inflow|buy|demand)", 2),
    (r"spdr gold.{0,20}(increase|add|inflow)", 2),
    # Price action up
    (r"gold (rally|rallies|surges?|climbs?|rises?|jumps?|hits? (new )?high)", 2),
    (r"gold (above|breaks? above|tops?)\s+\$?[\d,]+", 2),
    (r"gold (price)?.{0,10}(record|all.time high)", 3),
    # Geopolitics
    (r"geopolit.{0,20}(tension|risk|crisis|conflict)", 2),
    (r"war (escalat|intensif|spread)", 2),
    (r"sanction[s]?.{0,20}(Russia|Iran|China)", 2),
    (r"military (action|strike|conflict)", 2),
    # Inflation / macro
    (r"inflation (ris|surges?|accelerat|hotter)", 2),
    (r"cpi (beat|above|surges?|hot|rise)", 2),
    (r"stagflation", 3),
    # Institutional smart money
    (r"iceberg (order|detected|buy)", 3),
    (r"liquidity grab.{0,30}(buy|long|upside)", 3),
    (r"smart money.{0,20}(buy|long|bullish)", 3),
    (r"institutional (buy|inflow|demand)", 3),
    (r"cot.{0,20}(net long|long position|bullish)", 3),
    (r"open interest.{0,20}(rise|increase).{0,20}gold", 2),
]

BEARISH_PATTERNS: list[tuple[str, int]] = [
    # Fed / rates
    (r"rate hike[s]?", 2),
    (r"\bhawkish\b", 2),
    (r"monetary tightening", 2),
    (r"higher.{0,10}rate[s]?.{0,10}longer", 2),
    (r"quantitative tightening", 2),
    # Dollar strength
    (r"dollar (strengthen|surges?|rallies?|climbs?|rises?)", 2),
    (r"dxy (rises?|rallies?|strengthen|climbs?)", 2),
    (r"strong.{0,10}dollar", 2),
    # Risk on
    (r"risk.?on", 2),
    (r"equit(y|ies) (rally|rise|surge)", 2),
    (r"stock[s]? (rally|rise|surge)", 1),
    # Price action down
    (r"gold (drops?|falls?|declines?|slumps?|tumbles?|retreats?|plunges?)", 2),
    (r"gold (sell.?off|correction|reversal)", 2),
    (r"gold (below|breaks? below)\s+\$?[\d,]+", 2),
    # Strong economy (reduces safe-haven demand)
    (r"(strong|solid|beat).{0,15}(jobs|payroll|nfp|employment)", 2),
    (r"gdp (beat|above|stronger|growth)", 2),
    (r"economy (stronger|robust|resilient)", 1),
    # Selling signals
    (r"central bank[s]?.{0,30}(sell|selling|reduce|trim).{0,20}gold", 3),
    (r"etf (outflow|selling|redemption)", 2),
    (r"gold etf.{0,20}(outflow|decline)", 2),
    # Smart money bearish
    (r"iceberg.{0,30}(sell|short|downside)", 3),
    (r"liquidity grab.{0,30}(sell|short|downside)", 3),
    (r"smart money.{0,20}(sell|short|bearish)", 3),
    (r"cot.{0,20}(net short|short position|bearish)", 3),
]

HIGH_IMPACT_PATTERNS: list[str] = [
    r"\bfomc\b",
    r"fed (decision|meeting|statement|minutes)",
    r"rate decision",
    r"cpi (data|report|release|print)",
    r"inflation (data|report|release|print)",
    r"non.?farm payroll[s]?",
    r"\bnfp\b",
    r"powell (speak|statement|testimony|remarks)",
    r"ecb (decision|meeting|rate)",
    r"bank of england",
    r"central bank (decision|meeting|rate)",
    r"war (declaration|escalat|breaks? out)",
    r"nuclear",
    r"bank (collapse|failure|run)",
    r"debt (default|crisis|ceiling)",
    r"iceberg (order|detected)",
    r"liquidity grab",
    r"open interest.{0,30}(spike|surge|jump)",
]

MEDIUM_IMPACT_PATTERNS: list[str] = [
    r"\bgdp\b",
    r"unemployment (rate|data|claim)",
    r"\bpce\b",
    r"bond yield[s]?",
    r"10.year (treasury|yield)",
    r"manufacturing (pmi|data|index)",
    r"consumer (confidence|sentiment|spending)",
    r"trade (deficit|surplus|balance)",
    r"central bank",
    r"gold (demand|supply|production)",
    r"mining (output|production|company)",
    r"etf (flow|demand|holding)",
]

# Sources classified as institutional (higher trust for divergence analysis)
INSTITUTIONAL_SOURCES = {
    "reuters", "bloomberg", "cme", "wsj", "ft.com", "financialtimes",
    "centralbank", "fed.", "ecb.", "bis.org", "gold.org", "kitco",
    "barchart", "investing.com", "marketwatch",
}

RETAIL_SOURCES = {
    "reddit", "twitter", "x.com", "forexfactory", "tradingview",
    "myfxbook", "dailyfx", "fxstreet",
}


# ── Core Extraction Engine ─────────────────────────────────────────────────────

def _clean_text(text: str) -> str:
    """Strip HTML tags, entities, and collapse whitespace. Zero hallucination pre-step."""
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"&nbsp;", " ", text)
    text = re.sub(r"&amp;", "&", text)
    text = re.sub(r"&lt;", "<", text)
    text = re.sub(r"&gt;", ">", text)
    text = re.sub(r"&[a-zA-Z]+;", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def _extract_sentences(text: str) -> list[str]:
    """Split text into sentences for evidence extraction."""
    text = _clean_text(text)
    sentences = re.split(r"(?<=[.!?])\s+", text)
    return [s.strip() for s in sentences if len(s.strip()) > 20]


def _find_evidence(sentences: list[str], patterns: list[tuple[str, int]]) -> list[tuple[str, str, int]]:
    """
    Return list of (sentence, pattern_matched, weight) tuples.
    Only returns sentences that actually contain a matching pattern.
    """
    hits = []
    for sentence in sentences:
        low = sentence.lower()
        for pattern, weight in patterns:
            if re.search(pattern, low):
                hits.append((sentence, pattern, weight))
                break  # one hit per sentence
    return hits


def _calc_impact(text_lower: str) -> str:
    if any(re.search(p, text_lower) for p in HIGH_IMPACT_PATTERNS):
        return "high"
    if any(re.search(p, text_lower) for p in MEDIUM_IMPACT_PATTERNS):
        return "medium"
    return "low"


def _source_tier(source_url: str) -> str:
    """Classify source as 'institutional', 'retail', or 'unknown'."""
    low = source_url.lower()
    if any(s in low for s in INSTITUTIONAL_SOURCES):
        return "institutional"
    if any(s in low for s in RETAIL_SOURCES):
        return "retail"
    return "unknown"


# ── Public API ─────────────────────────────────────────────────────────────────

def strict_analyze(title: str, content: str, source_url: str = "") -> dict:
    """
    Analyze a single article with zero hallucination.

    Returns:
        sentiment:   'bullish' | 'bearish' | 'neutral'
        impact:      'high' | 'medium' | 'low'
        evidence:    list of actual sentences that triggered the signal
        signals:     list of {pattern, direction, weight, sentence}
        summary:     most impactful sentence found in the text (NEVER generated)
        confidence:  0.0–1.0 based on total pattern weight
        source_tier: 'institutional' | 'retail' | 'unknown'
    """
    full_text = _clean_text((title + ". " + content).strip())
    sentences = _extract_sentences(full_text)
    text_lower = full_text.lower()

    bull_hits = _find_evidence(sentences, BULLISH_PATTERNS)
    bear_hits = _find_evidence(sentences, BEARISH_PATTERNS)

    bull_score = sum(w for _, _, w in bull_hits)
    bear_score = sum(w for _, _, w in bear_hits)

    # Sentiment — only assigned if clear evidence exists
    if bull_score == 0 and bear_score == 0:
        sentiment = "neutral"
        confidence = 0.0
    elif bull_score > bear_score:
        sentiment = "bullish"
        confidence = min(1.0, bull_score / (bull_score + bear_score + 1))
    elif bear_score > bull_score:
        sentiment = "bearish"
        confidence = min(1.0, bear_score / (bull_score + bear_score + 1))
    else:
        sentiment = "neutral"
        confidence = 0.0

    # Evidence quotes (actual sentences from source)
    evidence_sentences = [s for s, _, _ in (bull_hits + bear_hits)]
    evidence_sentences = list(dict.fromkeys(evidence_sentences))[:4]  # dedup, max 4

    # Summary = highest-weight evidence sentence (extracted, not generated)
    all_hits = bull_hits + bear_hits
    if all_hits:
        best = max(all_hits, key=lambda x: x[2])
        summary = best[0][:200]
    else:
        summary = title[:200]  # fallback: article title, not invented

    # Signals list for audit trail
    signals = []
    for sentence, pattern, weight in bull_hits[:3]:
        signals.append({"direction": "bullish", "pattern": pattern,
                         "weight": weight, "evidence": sentence[:150]})
    for sentence, pattern, weight in bear_hits[:3]:
        signals.append({"direction": "bearish", "pattern": pattern,
                         "weight": weight, "evidence": sentence[:150]})

    return {
        "sentiment":   sentiment,
        "impact":      _calc_impact(text_lower),
        "confidence":  round(confidence, 2),
        "summary":     summary,
        "evidence":    evidence_sentences,
        "signals":     signals,
        "source_tier": _source_tier(source_url),
        "bull_score":  bull_score,
        "bear_score":  bear_score,
    }


def detect_divergence(enriched_articles: list[dict]) -> dict:
    """
    Cross-reference institutional vs retail sentiment.
    Returns divergence alert when smart money contradicts retail crowd.

    SMART_MONEY_DIVERGENCE = institutional bearish + retail bullish
    (or vice versa) — the classic setup for a liquidity trap.
    """
    inst_bull = inst_bear = 0
    retail_bull = retail_bear = 0
    total_inst = total_retail = 0

    for art in enriched_articles:
        tier = art.get("source_tier", "unknown")
        sent = art.get("sentiment", "neutral")
        conf = art.get("confidence", 0)

        if tier == "institutional" and conf > 0.3:
            total_inst += 1
            if sent == "bullish":
                inst_bull += 1
            elif sent == "bearish":
                inst_bear += 1
        elif tier == "retail" and conf > 0.3:
            total_retail += 1
            if sent == "bullish":
                retail_bull += 1
            elif sent == "bearish":
                retail_bear += 1

    divergence = False
    divergence_type = None
    divergence_score = 0.0

    if total_inst >= 2 and total_retail >= 2:
        inst_bias = (inst_bull - inst_bear) / total_inst
        retail_bias = (retail_bull - retail_bear) / total_retail

        # Divergence when they pull in opposite directions
        if inst_bias > 0.3 and retail_bias < -0.3:
            divergence = True
            divergence_type = "SMART_MONEY_LONG"
            divergence_score = round((inst_bias - retail_bias) / 2, 2)
        elif inst_bias < -0.3 and retail_bias > 0.3:
            divergence = True
            divergence_type = "SMART_MONEY_SHORT"
            divergence_score = round((retail_bias - inst_bias) / 2, 2)

    return {
        "divergence":       divergence,
        "divergence_type":  divergence_type,
        "divergence_score": divergence_score,
        "institutional": {
            "total":   total_inst,
            "bullish": inst_bull,
            "bearish": inst_bear,
        },
        "retail": {
            "total":   total_retail,
            "bullish": retail_bull,
            "bearish": retail_bear,
        },
    }
