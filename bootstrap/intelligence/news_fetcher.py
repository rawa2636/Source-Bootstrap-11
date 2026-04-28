import feedparser
import sys
import os
from concurrent.futures import ThreadPoolExecutor, as_completed

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from utils import get_random_active
from intelligence.llm_router import analyze_with_llm

STATIC_FEEDS = [
    "https://news.google.com/rss/search?q=gold+XAUUSD",
    "https://news.google.com/rss/search?q=federal+reserve+gold",
    "https://feeds.finance.yahoo.com/rss/2.0/headline?s=GC=F&region=US&lang=en-US",
]


def fetch_news() -> list[dict]:
    feeds = list(STATIC_FEEDS)

    dynamic_source = get_random_active()
    if dynamic_source and dynamic_source.startswith("http"):
        feeds.append(dynamic_source)

    news = []
    for url in feeds:
        try:
            feed = feedparser.parse(url)
            for entry in feed.entries[:5]:
                news.append({
                    "title": entry.get("title", ""),
                    "content": entry.get("summary", ""),
                    "source": url,
                    "published": entry.get("published", ""),
                    "sentiment": "neutral",
                    "impact": "low",
                    "summary": "",
                })
        except Exception:
            continue

    return news


def _enrich_one(item: dict) -> dict:
    text = item["title"] + " " + item.get("content", "")
    ai = analyze_with_llm(text)
    return {
        "title": item["title"],
        "source": item.get("source", ""),
        "published": item.get("published", ""),
        "summary": ai.get("summary", item["title"][:120]),
        "sentiment": ai.get("sentiment", "neutral"),
        "impact": ai.get("impact", "low"),
    }


def enrich_news(news: list[dict]) -> list[dict]:
    enriched = []
    with ThreadPoolExecutor(max_workers=6) as pool:
        futures = {pool.submit(_enrich_one, item): item for item in news}
        for future in as_completed(futures):
            try:
                enriched.append(future.result())
            except Exception:
                item = futures[future]
                enriched.append({
                    "title": item["title"],
                    "source": item.get("source", ""),
                    "published": item.get("published", ""),
                    "summary": item["title"][:120],
                    "sentiment": "neutral",
                    "impact": "low",
                })
    return enriched
