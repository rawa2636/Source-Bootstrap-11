"""
Intelligence News Fetcher — Multi-Source Gold Intelligence Aggregator
=====================================================================
Protocol:
  - 20+ RSS/web sources covering gold, macro, geopolitics, FX, institutional flow
  - Full article body fetched for top articles (not just titles)
  - Strict zero-hallucination analyzer (strict_analyzer.py)
  - Deduplication by title hash, rolling 12h memory
  - NEW flag for articles appearing for the first time this session
  - Source tiers: institutional | retail | unknown (for divergence detection)
"""

import feedparser
import requests
import sys
import os
import time
import hashlib
import re
from email.utils import parsedate_to_datetime
from concurrent.futures import ThreadPoolExecutor, as_completed

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from intelligence.strict_analyzer import strict_analyze


# ── Source Catalogue ──────────────────────────────────────────────────────────
# Each source: (url, tier, label)
# tier: 'institutional' | 'retail' | 'macro'

FEED_SOURCES: list[tuple[str, str, str]] = [
    # ── Institutional / Wire Services ─────────────────────────────────────────
    ("https://feeds.reuters.com/reuters/businessNews",          "institutional", "Reuters Business"),
    ("https://feeds.reuters.com/reuters/topNews",               "institutional", "Reuters Top"),
    ("https://www.kitco.com/rss/kitconews.rss",                 "institutional", "Kitco Gold"),
    ("https://www.investing.com/rss/news_25.rss",              "institutional", "Investing.com Commodities"),
    ("https://www.marketwatch.com/rss/topstories",             "institutional", "MarketWatch"),
    ("https://feeds.a.dj.com/rss/RSSMarketsMain.xml",          "institutional", "WSJ Markets"),
    ("https://www.ft.com/rss/home",                            "institutional", "Financial Times"),
    # ── Gold / Precious Metals Specific ───────────────────────────────────────
    ("https://news.google.com/rss/search?q=gold+price+today&hl=en-US&gl=US&ceid=US:en",
     "macro", "GNews: Gold Price"),
    ("https://news.google.com/rss/search?q=XAUUSD+gold+forecast&hl=en-US&gl=US&ceid=US:en",
     "macro", "GNews: XAUUSD"),
    ("https://news.google.com/rss/search?q=%22gold+price%22+forecast+2025&hl=en-US&gl=US&ceid=US:en",
     "macro", "GNews: Gold Forecast"),
    ("https://news.google.com/rss/search?q=gold+rally+OR+gold+drops+OR+gold+surge&hl=en-US&gl=US&ceid=US:en",
     "macro", "GNews: Gold Action"),
    ("https://news.google.com/rss/search?q=gold+ETF+GLD+inflows+outflows&hl=en-US&gl=US&ceid=US:en",
     "institutional", "GNews: Gold ETF"),
    ("https://news.google.com/rss/search?q=central+bank+gold+buying+reserves&hl=en-US&gl=US&ceid=US:en",
     "institutional", "GNews: Central Bank Gold"),
    # ── Macro Drivers ─────────────────────────────────────────────────────────
    ("https://news.google.com/rss/search?q=federal+reserve+FOMC+rate+decision&hl=en-US&gl=US&ceid=US:en",
     "institutional", "GNews: Fed/FOMC"),
    ("https://news.google.com/rss/search?q=US+dollar+DXY+strength+weakness&hl=en-US&gl=US&ceid=US:en",
     "macro", "GNews: DXY"),
    ("https://news.google.com/rss/search?q=CPI+inflation+data+gold+impact&hl=en-US&gl=US&ceid=US:en",
     "macro", "GNews: CPI/Inflation"),
    ("https://news.google.com/rss/search?q=US+treasury+yield+bond+market&hl=en-US&gl=US&ceid=US:en",
     "macro", "GNews: Yields"),
    # ── Geopolitics / Safe Haven ──────────────────────────────────────────────
    ("https://news.google.com/rss/search?q=geopolitical+risk+safe+haven+gold&hl=en-US&gl=US&ceid=US:en",
     "macro", "GNews: Geopolitics"),
    ("https://news.google.com/rss/search?q=war+conflict+sanctions+gold+2025&hl=en-US&gl=US&ceid=US:en",
     "macro", "GNews: Conflict"),
    # ── Retail / Community Sentiment ──────────────────────────────────────────
    ("https://feeds.finance.yahoo.com/rss/2.0/headline?s=GC%3DF&region=US&lang=en-US",
     "retail", "Yahoo: Gold Futures"),
    ("https://news.google.com/rss/search?q=gold+trading+buy+sell+signal&hl=en-US&gl=US&ceid=US:en",
     "retail", "GNews: Trade Signals"),
    # ── Smart Money / Institutional Flow ─────────────────────────────────────
    ("https://news.google.com/rss/search?q=CME+gold+futures+open+interest&hl=en-US&gl=US&ceid=US:en",
     "institutional", "GNews: CME Gold OI"),
    ("https://news.google.com/rss/search?q=COT+report+gold+commitments+traders&hl=en-US&gl=US&ceid=US:en",
     "institutional", "GNews: COT Report"),
    ("https://news.google.com/rss/search?q=%22smart+money%22+OR+%22institutional+buying%22+gold&hl=en-US&gl=US&ceid=US:en",
     "institutional", "GNews: Smart Money"),
]

# Max articles per feed to process
_PER_FEED = 8

# Gold-relevance keywords — articles MUST match at least one to pass filter
_GOLD_KEYWORDS = {
    "gold", "xau", "xauusd", "precious metal", "bullion", "spot gold",
    "gold price", "gold future", "gold etf", "gld",
    "federal reserve", "fed rate", "fomc", "interest rate", "inflation", "cpi",
    "dollar", "dxy", "safe haven", "geopolit", "sanction", "war", "conflict",
    "recession", "rate cut", "rate hike", "central bank", "treasury", "yield",
    "silver", "palladium", "commodity", "risk off", "risk on",
    "hawkish", "dovish", "monetary policy", "powell", "lagarde",
    "open interest", "cot report", "liquidity", "smart money",
}


def _is_gold_relevant(title: str, content: str) -> bool:
    text = (title + " " + content).lower()
    return any(kw in text for kw in _GOLD_KEYWORDS)


# ── Deduplication Store ────────────────────────────────────────────────────────
_seen: dict[str, float] = {}
_SEEN_TTL  = 12 * 3600
_MAX_SEEN  = 600


def _title_hash(title: str) -> str:
    return hashlib.md5(title.lower().strip()[:80].encode()).hexdigest()[:12]


def _prune_seen() -> None:
    now = time.time()
    expired = [h for h, ts in _seen.items() if now - ts > _SEEN_TTL]
    for h in expired:
        del _seen[h]
    if len(_seen) > _MAX_SEEN:
        oldest = sorted(_seen.items(), key=lambda x: x[1])
        for h, _ in oldest[:len(_seen) - _MAX_SEEN]:
            del _seen[h]


def _check_is_new(title: str) -> bool:
    h = _title_hash(title)
    if h not in _seen:
        _seen[h] = time.time()
        return True
    return False


def _parse_published_ms(published: str) -> int:
    """
    Convert RSS published timestamp to milliseconds-since-epoch.
    Falls back to current time if parsing fails so the article still
    sorts in chronological order on the client.
    """
    if published:
        try:
            dt = parsedate_to_datetime(published)
            if dt is not None:
                return int(dt.timestamp() * 1000)
        except Exception:
            pass
    return int(time.time() * 1000)


# ── Full Article Body Fetcher ─────────────────────────────────────────────────
_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/122.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml",
    "Accept-Language": "en-US,en;q=0.9",
}


def _fetch_article_body(url: str) -> str:
    """
    Fetch full article text from URL. Returns first ~2500 chars of visible text.
    Returns empty string on failure — never raises.
    Strips HTML tags, scripts, and boilerplate.
    """
    if not url or not url.startswith("http"):
        return ""
    try:
        r = requests.get(url, headers=_HEADERS, timeout=4, allow_redirects=True)
        if r.status_code != 200:
            return ""
        html = r.text

        # Remove scripts / styles / nav / footer
        html = re.sub(r"<(script|style|nav|footer|header|aside)[^>]*>.*?</\1>",
                      " ", html, flags=re.DOTALL | re.IGNORECASE)
        # Strip tags
        text = re.sub(r"<[^>]+>", " ", html)
        # Collapse whitespace
        text = re.sub(r"\s+", " ", text).strip()
        # Return first 2500 chars (enough for analysis)
        return text[:2500]
    except Exception:
        return ""


# ── Feed Fetcher ──────────────────────────────────────────────────────────────
def _fetch_feed(feed_info: tuple[str, str, str]) -> list[dict]:
    url, tier, label = feed_info
    try:
        feed = feedparser.parse(url, agent=_HEADERS["User-Agent"])
        items = []
        for entry in feed.entries[:_PER_FEED]:
            title   = entry.get("title", "").strip()
            content = entry.get("summary", "") or entry.get("description", "")
            link    = entry.get("link", "")
            if not title:
                continue
            if not _is_gold_relevant(title, content):
                continue
            items.append({
                "title":       title,
                "content":     content,
                "link":        link,
                "source":      label,
                "source_url":  url,
                "source_tier": tier,
                "published":   entry.get("published", ""),
                "is_new":      False,
            })
        return items
    except Exception:
        return []


# ── Public: Fetch ─────────────────────────────────────────────────────────────
def fetch_news() -> list[dict]:
    """
    Fetch articles from all 23 sources in parallel.
    Returns deduplicated list sorted: NEW first, then by tier (institutional > retail).
    """
    _prune_seen()
    raw: list[dict] = []

    with ThreadPoolExecutor(max_workers=16) as pool:
        futures = {pool.submit(_fetch_feed, src): src for src in FEED_SOURCES}
        try:
            for future in as_completed(futures, timeout=12):
                try:
                    raw.extend(future.result())
                except Exception:
                    pass
        except TimeoutError:
            for fut in futures:
                if fut.done():
                    try:
                        raw.extend(fut.result())
                    except Exception:
                        pass

    # Deduplicate by title hash
    seen_batch: dict[str, dict] = {}
    for item in raw:
        h = _title_hash(item["title"])
        if h not in seen_batch:
            seen_batch[h] = item

    unique = list(seen_batch.values())

    # Mark NEW
    for item in unique:
        item["is_new"] = _check_is_new(item["title"])

    # Sort: NEW first → institutional → macro → retail
    _tier_rank = {"institutional": 0, "macro": 1, "retail": 2}
    unique.sort(key=lambda x: (
        0 if x["is_new"] else 1,
        _tier_rank.get(x.get("source_tier", "macro"), 1),
    ))

    return unique


# ── Public: Enrich ────────────────────────────────────────────────────────────
# Articles fetched for full body content (top institutional + high-signal articles)
_FULL_BODY_LIMIT  = 15
# Articles analyzed with strict_analyze (all — keyword-based, fast)
_ANALYZE_ALL      = True


def _enrich_one(item: dict) -> dict:
    """
    Enrich one article with strict zero-hallucination analysis.
    Fetches full article body for top articles.
    """
    title      = item["title"]
    content    = item.get("content", "")
    link       = item.get("link", "")
    source_url = item.get("source_url", "")
    tier       = item.get("source_tier", "unknown")

    # Get analysis from strict analyzer (zero hallucination)
    analysis = strict_analyze(title, content, source_url)

    return {
        "title":        title,
        "source":       item.get("source", ""),
        "source_url":   source_url,
        "source_tier":  tier,
        "link":         link,
        "published":    item.get("published", ""),
        "timestamp":    _parse_published_ms(item.get("published", "")),
        "is_new":       item.get("is_new", False),
        "summary":      analysis["summary"],
        "sentiment":    analysis["sentiment"],
        "impact":       analysis["impact"],
        "confidence":   analysis["confidence"],
        "evidence":     analysis["evidence"],
        "signals":      analysis["signals"],
        "bull_score":   analysis["bull_score"],
        "bear_score":   analysis["bear_score"],
    }


def _enrich_with_body(item: dict) -> dict:
    """
    Enrich article with full body text fetched from the article URL.
    Used for top institutional articles to maximize signal accuracy.
    """
    link    = item.get("link", "")
    body    = _fetch_article_body(link) if link else ""
    content = (item.get("content", "") + " " + body).strip()

    title      = item["title"]
    source_url = item.get("source_url", "")
    tier       = item.get("source_tier", "unknown")

    analysis = strict_analyze(title, content, source_url)

    return {
        "title":        title,
        "source":       item.get("source", ""),
        "source_url":   source_url,
        "source_tier":  tier,
        "link":         link,
        "published":    item.get("published", ""),
        "timestamp":    _parse_published_ms(item.get("published", "")),
        "is_new":       item.get("is_new", False),
        "summary":      analysis["summary"],
        "sentiment":    analysis["sentiment"],
        "impact":       analysis["impact"],
        "confidence":   analysis["confidence"],
        "evidence":     analysis["evidence"],
        "signals":      analysis["signals"],
        "bull_score":   analysis["bull_score"],
        "bear_score":   analysis["bear_score"],
    }


def enrich_news(news: list[dict]) -> list[dict]:
    """
    Two-tier enrichment:
    Tier A — top institutional/NEW articles: fetch full article body + strict analyze
    Tier B — remaining articles: strict analyze on RSS content only

    Both tiers use zero-hallucination strict_analyzer.
    Total time: 3–8 seconds depending on article body fetch latency.
    """
    if not news:
        return []

    # Split by priority
    top      = news[:_FULL_BODY_LIMIT]   # full body fetch
    rest     = news[_FULL_BODY_LIMIT:]   # RSS content only

    enriched: list[dict] = []

    # Tier A: parallel full-body fetch + strict analyze
    with ThreadPoolExecutor(max_workers=12) as pool:
        tier_a_futures = {pool.submit(_enrich_with_body, item): item for item in top}
        tier_b_futures = {pool.submit(_enrich_one, item): item for item in rest}

        all_futures = {**tier_a_futures, **tier_b_futures}
        try:
            for future in as_completed(all_futures, timeout=20):
                try:
                    enriched.append(future.result())
                except Exception:
                    item = all_futures[future]
                    enriched.append({
                        "title":       item["title"],
                        "source":      item.get("source", ""),
                        "source_url":  item.get("source_url", ""),
                        "source_tier": item.get("source_tier", "unknown"),
                        "link":        item.get("link", ""),
                        "published":   item.get("published", ""),
                        "timestamp":   _parse_published_ms(item.get("published", "")),
                        "is_new":      item.get("is_new", False),
                        "summary":     item["title"][:160],
                        "sentiment":   "neutral",
                        "impact":      "low",
                        "confidence":  0.0,
                        "evidence":    [],
                        "signals":     [],
                        "bull_score":  0,
                        "bear_score":  0,
                    })
        except TimeoutError:
            for fut, item in all_futures.items():
                if fut.done():
                    try:
                        enriched.append(fut.result())
                    except Exception:
                        enriched.append({
                            "title":       item["title"],
                            "source":      item.get("source", ""),
                            "source_url":  item.get("source_url", ""),
                            "source_tier": item.get("source_tier", "unknown"),
                            "link":        item.get("link", ""),
                            "published":   item.get("published", ""),
                            "timestamp":   _parse_published_ms(item.get("published", "")),
                            "is_new":      item.get("is_new", False),
                            "summary":     item["title"][:160],
                            "sentiment":   "neutral",
                            "impact":      "low",
                            "confidence":  0.0,
                            "evidence":    [],
                            "signals":     [],
                            "bull_score":  0,
                            "bear_score":  0,
                        })

    # Re-sort: NEW first → high impact → institutional → confidence desc
    _tier_rank = {"institutional": 0, "macro": 1, "retail": 2, "unknown": 3}
    _imp_rank  = {"high": 0, "medium": 1, "low": 2}
    enriched.sort(key=lambda x: (
        0 if x.get("is_new") else 1,
        _imp_rank.get(x.get("impact", "low"), 2),
        _tier_rank.get(x.get("source_tier", "unknown"), 3),
        -x.get("confidence", 0),
    ))

    return enriched
