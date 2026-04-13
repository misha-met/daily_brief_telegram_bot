"""
summarise.py - Stage 4: Cluster and summarise fetched articles using Groq.

Takes RSS articles and Perplexity Discover stories, returns 5-8 clusters
each with a headline, one-sentence summary, and source links.
"""

from __future__ import annotations

import json
import logging
import re
from typing import Any

from groq import Groq

logger = logging.getLogger(__name__)

GROQ_MODEL = "meta-llama/llama-4-scout-17b-16e-instruct"
MAX_CLUSTERS = 8
MIN_CLUSTERS = 4

SYSTEM_PROMPT = """You are a news editor producing a concise daily intelligence brief.
Your job is to group related stories into clusters and summarise each one clearly.
You must respond with valid JSON only. No preamble, no markdown, no explanation."""

CLUSTER_PROMPT = """You are given two sets of news content from today.

=== RSS ARTICLES ===
{rss_block}

=== PERPLEXITY DISCOVER STORIES ===
{perplexity_block}

=== USER PREFERENCES ===
Interested in: {interests}
Not interested in: {exclusions}

=== TASK ===
Group the above into {min_clusters}-{max_clusters} clusters of related stories covering the most significant news today.

Rules:
- Merge RSS articles and Perplexity stories about the same topic into one cluster
- Prefer Perplexity links as the primary source where available, as they aggregate multiple outlets
- Drop any clusters that match topics in "Not interested in"
- Prioritise clusters that match topics in "Interested in"
- Each cluster needs at least one source link
- Write one clear sentence summarising the cluster, no filler phrases like "In a significant development"
- Rank clusters by significance, most important first

Return a JSON array with this exact schema:
[
  {{
    "headline": "Short descriptive headline",
    "summary": "One sentence summary of what happened and why it matters.",
    "sources": [
      {{"name": "Source name", "url": "https://..."}}
    ]
  }}
]"""


def _render_rss_block(articles: list[dict[str, str]]) -> str:
    lines: list[str] = []
    for a in articles:
        lines.append(f"[{a['source']}] {a['title']}")
        if a.get("summary"):
            lines.append(f"  {a['summary'][:200]}")
        if a.get("url"):
            lines.append(f"  URL: {a['url']}")
        lines.append("")
    return "\n".join(lines).strip()


def _render_perplexity_block(stories: list[dict[str, Any]]) -> str:
    if not stories:
        return "No Perplexity stories available today."
    lines: list[str] = []
    for s in stories:
        sources_count = f"[{s['sources']} sources] " if s.get("sources") else ""
        lines.append(f"{sources_count}{s['title']}")
        if s.get("summary"):
            lines.append(f"  {s['summary'][:200]}")
        if s.get("link"):
            lines.append(f"  URL: {s['link']}")
        lines.append("")
    return "\n".join(lines).strip()


def _parse_clusters(raw: str) -> list[dict[str, Any]]:
    """Extract JSON array from model response, handling markdown fences."""
    cleaned = raw.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```[a-z]*\n?", "", cleaned)
        cleaned = re.sub(r"\n?```$", "", cleaned)

    try:
        parsed = json.loads(cleaned)
        if isinstance(parsed, list):
            return parsed
        # Sometimes model wraps in an object
        if isinstance(parsed, dict):
            for value in parsed.values():
                if isinstance(value, list):
                    return value
    except json.JSONDecodeError:
        pass

    # Last resort: find array in response
    match = re.search(r"\[.*\]", cleaned, re.DOTALL)
    if match:
        try:
            return json.loads(match.group())
        except json.JSONDecodeError:
            pass

    return []


def _validate_cluster(cluster: Any) -> dict[str, Any] | None:
    """Ensure cluster has required fields and at least one valid source link."""
    if not isinstance(cluster, dict):
        return None

    headline = str(cluster.get("headline") or "").strip()
    summary = str(cluster.get("summary") or "").strip()
    sources = cluster.get("sources")

    if not headline or not summary:
        return None

    valid_sources: list[dict[str, str]] = []
    if isinstance(sources, list):
        for s in sources:
            if not isinstance(s, dict):
                continue
            name = str(s.get("name") or "").strip()
            url = str(s.get("url") or "").strip()
            if name and url and url.startswith("http"):
                valid_sources.append({"name": name, "url": url})

    if not valid_sources:
        return None

    return {
        "headline": headline,
        "summary": summary,
        "sources": valid_sources,
    }


def summarise(
    rss: list[dict[str, str]],
    perplexity: list[dict[str, Any]],
    groq_api_key: str,
    interests: list[str] | None = None,
    exclusions: list[str] | None = None,
) -> list[dict[str, Any]]:
    """
    Call Groq to cluster and summarise fetched content.
    Returns a list of validated cluster dicts.
    """
    interests_str = ", ".join(interests) if interests else "None specified"
    exclusions_str = ", ".join(exclusions) if exclusions else "None specified"

    prompt = CLUSTER_PROMPT.format(
        rss_block=_render_rss_block(rss),
        perplexity_block=_render_perplexity_block(perplexity),
        interests=interests_str,
        exclusions=exclusions_str,
        min_clusters=MIN_CLUSTERS,
        max_clusters=MAX_CLUSTERS,
    )

    client = Groq(api_key=groq_api_key)

    try:
        response = client.chat.completions.create(
            model=GROQ_MODEL,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ],
            temperature=0.3,
            max_tokens=2500,
        )
        raw = response.choices[0].message.content or ""
    except Exception as exc:
        logger.error("Groq call failed: %s", exc)
        raise

    clusters = _parse_clusters(raw)
    validated = [_validate_cluster(c) for c in clusters]
    result = [c for c in validated if c is not None]

    logger.info("Summarise: %d clusters returned, %d valid", len(clusters), len(result))
    return result


# ---------------------------------------------------------------------------
# Quick test
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import asyncio
    import os
    from dotenv import load_dotenv
    from fetch import fetch_all

    load_dotenv()
    logging.basicConfig(level=logging.INFO)

    fetched = asyncio.run(fetch_all(os.getenv("TAVILY_API_KEY", "")))

    clusters = summarise(
        rss=fetched["rss"],
        perplexity=fetched["perplexity"],
        groq_api_key=os.getenv("GROQ_API_KEY", ""),
    )

    print(f"\n=== {len(clusters)} Clusters ===\n")
    for i, c in enumerate(clusters, 1):
        print(f"{i}. {c['headline']}")
        print(f"   {c['summary']}")
        for s in c["sources"]:
            print(f"   - {s['name']}: {s['url']}")
        print()