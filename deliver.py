"""
deliver.py - Stage 5: Format clusters as Telegram HTML and deliver.

Telegram message limit is 4,096 characters. Messages are split at cluster
boundaries where possible to keep each cluster intact.
"""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

from telegram import Bot
from telegram.error import TelegramError

logger = logging.getLogger(__name__)

TELEGRAM_LIMIT = 4096


def _format_cluster(cluster: dict[str, Any]) -> str:
    """
    Format a single cluster as Telegram HTML.

    Output shape:
        <b>Headline</b>
        Summary sentence.

        <a href="url">Source</a> · <a href="url">Source</a>
    """
    headline = cluster.get("headline", "")
    summary = cluster.get("summary", "")
    sources = cluster.get("sources", [])

    source_links = " · ".join(
        f'<a href="{s["url"]}">{s["name"]}</a>'
        for s in sources
        if s.get("url") and s.get("name")
    )

    parts = [f"<b>{headline}</b>", summary]
    if source_links:
        parts.append(source_links)

    return "\n".join(parts)


def _build_header() -> str:
    now = datetime.now(ZoneInfo("Europe/Dublin"))
    date_str = now.strftime("%A %d %B %Y")
    return f"<b>Daily Brief — {date_str}</b>"


def _split_into_messages(header: str, clusters: list[dict[str, Any]]) -> list[str]:
    """
    Pack clusters into messages under the 4,096 character limit.
    Always keeps each cluster intact, never splits mid-cluster.
    Header is prepended to the first message only.
    """
    formatted = [_format_cluster(c) for c in clusters]
    messages: list[str] = []
    current_parts: list[str] = []
    current_len = 0

    def flush() -> None:
        if current_parts:
            messages.append("\n\n".join(current_parts))
        current_parts.clear()
        nonlocal current_len
        current_len = 0

    # First message starts with the header
    current_parts.append(header)
    current_len = len(header)

    for block in formatted:
        # +2 for the \n\n separator
        needed = len(block) + 2
        if current_len + needed > TELEGRAM_LIMIT:
            flush()
        current_parts.append(block)
        current_len += needed

    flush()
    return messages


async def deliver(
    clusters: list[dict[str, Any]],
    bot_token: str,
    chat_id: str,
) -> bool:
    """
    Format and send clusters to Telegram.
    Returns True if all messages sent successfully.
    """
    if not clusters:
        logger.warning("No clusters to deliver")
        return False

    header = _build_header()
    messages = _split_into_messages(header, clusters)
    bot = Bot(token=bot_token)
    success = True

    for i, text in enumerate(messages, 1):
        try:
            await bot.send_message(
                chat_id=chat_id,
                text=text,
                parse_mode="HTML",
                disable_web_page_preview=True,
            )
            logger.info("Sent message %d/%d (%d chars)", i, len(messages), len(text))
        except TelegramError as exc:
            logger.error("Failed to send message %d/%d: %s", i, len(messages), exc)
            success = False

    return success


# ---------------------------------------------------------------------------
# Quick test - prints formatted output without sending
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import asyncio
    import os
    from dotenv import load_dotenv
    from fetch import fetch_all
    from summarise import summarise

    load_dotenv()
    logging.basicConfig(level=logging.INFO)

    fetched = asyncio.run(fetch_all(os.getenv("TAVILY_API_KEY", "")))
    clusters = summarise(
        rss=fetched["rss"],
        perplexity=fetched["perplexity"],
        groq_api_key=os.getenv("GROQ_API_KEY", ""),
    )

    header = _build_header()
    messages = _split_into_messages(header, clusters)

    print(f"\n=== {len(messages)} message(s) to send ===\n")
    for i, msg in enumerate(messages, 1):
        print(f"--- Message {i} ({len(msg)} chars) ---")
        print(msg)
        print()