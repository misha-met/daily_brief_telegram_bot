"""
fetch.py - Stage 2 & 3: Fetch RSS feeds and Perplexity Discover stories.
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
from typing import Any

import aiohttp
import feedparser

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# RSS feeds
# ---------------------------------------------------------------------------

FEEDS = [
    ("BBC", "http://feeds.bbci.co.uk/news/world/rss.xml"),
    ("Guardian", "https://www.theguardian.com/world/rss"),
    ("Al Jazeera", "https://www.aljazeera.com/xml/rss/all.xml"),
    ("Irish Times", "https://www.irishtimes.com/cmlink/news-1.1319192"),
    ("AP", "https://feeds.npr.org/1004/rss.xml"),
]

PERPLEXITY_DISCOVER_URL = "https://www.perplexity.ai/discover/top"
ARTICLES_PER_FEED = 8


def _clean_summary(text: str) -> str:
    """Strip HTML tags and collapse whitespace."""
    text = re.sub(r"<[^>]+>", "", text)
    return re.sub(r"\s+", " ", text).strip()[:400]


def _fetch_feeds_sync() -> list[dict[str, str]]:
    articles: list[dict[str, str]] = []
    for source, url in FEEDS:
        try:
            feed = feedparser.parse(url)
            for entry in feed.entries[:ARTICLES_PER_FEED]:
                title = str(entry.get("title") or "").strip()
                if not title:
                    continue
                articles.append({
                    "source": source,
                    "title": title,
                    "summary": _clean_summary(str(entry.get("summary") or "")),
                    "url": str(entry.get("link") or "").strip(),
                })
        except Exception as exc:
            logger.warning("RSS feed %s failed: %s", source, exc)
    return articles


async def fetch_rss() -> list[dict[str, str]]:
    """Fetch all RSS feeds concurrently in a thread (feedparser is sync)."""
    return await asyncio.to_thread(_fetch_feeds_sync)


# ---------------------------------------------------------------------------
# Perplexity Discover via Tavily Extract
# ---------------------------------------------------------------------------

def _parse_perplexity_stories(raw_text: str) -> list[dict[str, Any]]:
    """
    Parse Perplexity Discover stories from raw extracted markdown.
    Uses regex to pull title, summary, source count, and link per story block.
    """
    stories: list[dict[str, Any]] = []

    blocks = re.findall(
        r'\[\!\[Image.*?\]\(.*?\).*?\]\(https://www\.perplexity\.ai/discover/top/.*?\)',
        raw_text,
        re.DOTALL,
    )

    for block in blocks:
        link_match = re.search(r'\]\((https://www\.perplexity\.ai/discover/top/.*?)\)', block)
        link = link_match.group(1) if link_match else None
        if not link:
            continue

        sources_match = re.search(r'(\d+)\s+sources', block)
        sources = int(sources_match.group(1)) if sources_match else None

        # Strip image prefix and trailing junk
        cleaned = re.sub(r'^\[\!\[Image.*?\]\(.*?\)\s*', '', block)
        cleaned = re.split(r'!\[Image', cleaned)[0]
        cleaned = re.sub(r'\d+\s+sources.*$', '', cleaned).strip()

        if "Published" in cleaned:
            parts = cleaned.split("Published", 1)
            title = parts[0].strip()
            rest = re.sub(r'^\d+\s+\w+\s+ago\s*', '', parts[1].strip())
            summary = rest.strip() or None
        else:
            title = cleaned.strip()
            summary = None

        if not title:
            continue

        stories.append({
            "title": title,
            "summary": summary,
            "sources": sources,
            "link": link,
        })

    return stories


async def _fetch_perplexity_raw(tavily_api_key: str) -> str:
    """Call Tavily Extract to get raw markdown from Perplexity Discover."""
    payload = {
        "api_key": tavily_api_key,
        "urls": [PERPLEXITY_DISCOVER_URL],
        "extract_depth": "advanced",
        "use_cache": False,
        "format": "markdown",
    }

    for attempt in range(1, 3):
        try:
            timeout = aiohttp.ClientTimeout(total=30)
            async with aiohttp.ClientSession(timeout=timeout) as session:
                async with session.post("https://api.tavily.com/extract", json=payload) as resp:
                    body = await resp.text()
                    if resp.status >= 400:
                        raise RuntimeError(f"HTTP {resp.status}: {body[:300]}")
                    data = json.loads(body)

            results = data.get("results") if isinstance(data, dict) else []
            if not isinstance(results, list) or not results:
                raise RuntimeError("No results from Tavily Extract")

            raw = (results[0] if isinstance(results[0], dict) else {}).get("raw_content", "")
            if not raw:
                raise RuntimeError("Empty raw_content from Tavily Extract")

            return raw

        except Exception as exc:
            if attempt == 2:
                raise RuntimeError(f"Tavily Extract failed: {exc}") from exc
            await asyncio.sleep(2)

    raise RuntimeError("Tavily Extract: unexpected exit")


async def fetch_perplexity(tavily_api_key: str) -> list[dict[str, Any]]:
    """
    Fetch and parse Perplexity Discover stories.
    Returns an empty list if TAVILY_API_KEY is missing or fetch fails.
    """
    if not tavily_api_key:
        logger.warning("Perplexity Discover skipped: TAVILY_API_KEY not set")
        return []
    try:
        raw = await _fetch_perplexity_raw(tavily_api_key)
        stories = _parse_perplexity_stories(raw)
        logger.info("Perplexity Discover: fetched %d stories", len(stories))
        return stories[:8]
    except Exception as exc:
        logger.warning("Perplexity Discover fetch failed: %s", exc)
        return []


# ---------------------------------------------------------------------------
# Combined fetch
# ---------------------------------------------------------------------------

async def fetch_all(tavily_api_key: str) -> dict[str, Any]:
    """
    Run RSS and Perplexity fetches concurrently.
    Returns {"rss": [...], "perplexity": [...]}.
    """
    rss_task = asyncio.create_task(fetch_rss())
    perplexity_task = asyncio.create_task(fetch_perplexity(tavily_api_key))

    rss, perplexity = await asyncio.gather(rss_task, perplexity_task)

    logger.info("Fetch complete: %d RSS articles, %d Perplexity stories", len(rss), len(perplexity))
    return {"rss": rss, "perplexity": perplexity}


# ---------------------------------------------------------------------------
# Quick test
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import os
    from dotenv import load_dotenv

    load_dotenv()
    logging.basicConfig(level=logging.INFO)

    result = asyncio.run(fetch_all(os.getenv("TAVILY_API_KEY", "")))

    print(f"\n=== RSS ({len(result['rss'])} articles) ===")
    for a in result["rss"][:3]:
        print(f"  [{a['source']}] {a['title']}")

    print(f"\n=== Perplexity Discover ({len(result['perplexity'])} stories) ===")
    for s in result["perplexity"][:3]:
        print(f"  [{s.get('sources', '?')} sources] {s['title']}")