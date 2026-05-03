"""
Async Batch Scraper — Parallel Page Fetcher
===========================================
Fetches many URLs concurrently with a single aiohttp session.
Returns truncated text bodies ready to feed into LLM analysis.

Use crawl_pages(urls) for synchronous callers (creates its own loop).
"""

import asyncio
import aiohttp
import re

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/122.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml",
    "Accept-Language": "en-US,en;q=0.9",
}

DEFAULT_LIMIT   = 20
DEFAULT_TIMEOUT = 6
SNIPPET_CHARS   = 2000


async def _fetch(session: aiohttp.ClientSession, url: str) -> str | None:
    try:
        async with session.get(
            url,
            headers=HEADERS,
            timeout=aiohttp.ClientTimeout(total=DEFAULT_TIMEOUT),
            allow_redirects=True,
        ) as r:
            if r.status != 200:
                return None
            return await r.text(errors="ignore")
    except Exception:
        return None


async def fetch_many(urls: list[str], limit: int = DEFAULT_LIMIT) -> list[str | None]:
    """Fetch many URLs concurrently. Returns raw HTML or None per URL (in input order)."""
    connector = aiohttp.TCPConnector(limit=limit)
    async with aiohttp.ClientSession(connector=connector) as session:
        return await asyncio.gather(*[_fetch(session, u) for u in urls])


def _strip_html(html: str) -> str:
    html = re.sub(r"<(script|style|nav|footer|header|aside)[^>]*>.*?</\1>",
                  " ", html, flags=re.DOTALL | re.IGNORECASE)
    text = re.sub(r"<[^>]+>", " ", html)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def crawl_pages(urls: list[str], limit: int = DEFAULT_LIMIT) -> list[str]:
    """
    Sync wrapper: fetch all `urls` in parallel and return clean text snippets.
    Drops URLs that fail. Each snippet is truncated to SNIPPET_CHARS.
    """
    if not urls:
        return []

    # Run inside a fresh event loop so this works from sync code (FastAPI handlers, etc.).
    try:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            # Already inside an event loop (rare in worker threads): use a new one.
            new_loop = asyncio.new_event_loop()
            try:
                html_list = new_loop.run_until_complete(fetch_many(urls, limit))
            finally:
                new_loop.close()
        else:
            html_list = loop.run_until_complete(fetch_many(urls, limit))
    except RuntimeError:
        html_list = asyncio.run(fetch_many(urls, limit))

    return [_strip_html(h)[:SNIPPET_CHARS] for h in html_list if h]
