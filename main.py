"""
main.py - Entry point. Telegram bot with /brief command.
"""

from __future__ import annotations

import logging
import os

from dotenv import load_dotenv
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes

from fetch import fetch_all
from summarise import summarise
from deliver import deliver
from preferences import add_interest, add_exclusion, get_all_preferences

load_dotenv()
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
TAVILY_API_KEY = os.getenv("TAVILY_API_KEY", "")
BOT_TOKEN = os.getenv("BOT_TOKEN", "")
CHAT_ID = os.getenv("CHAT_ID", "")


async def brief_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /brief - fetch, summarise and deliver the news."""
    chat_id = str(update.effective_chat.id)

    await update.message.reply_text("Fetching news, give me a moment...")

    try:
        prefs = get_all_preferences()
        interests = prefs.get("interests")
        exclusions = prefs.get("exclusions")

        fetched = await fetch_all(TAVILY_API_KEY)
        clusters = summarise(
            rss=fetched["rss"],
            perplexity=fetched["perplexity"],
            groq_api_key=GROQ_API_KEY,
            interests=interests,
            exclusions=exclusions,
        )
        await deliver(clusters, BOT_TOKEN, chat_id)

    except Exception as exc:
        logger.exception("Brief command failed: %s", exc)
        await update.message.reply_text("Something went wrong, check the logs.")


async def interested_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /interested [keywords] - adds keywords to interests list."""
    if not context.args:
        await update.message.reply_text("Please provide at least one keyword. Usage: /interested crypto AI")
        return

    # Join all arguments into a single phrase
    keyword = " ".join(context.args).strip()
    
    if keyword:
        add_interest(keyword)
        await update.message.reply_text(f"Added '{keyword}' to your interests.")
    else:
        await update.message.reply_text("Invalid keyword.")


async def not_interested_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /notinterested [keywords] - adds keywords to exclusions list."""
    if not context.args:
        await update.message.reply_text("Please provide at least one keyword. Usage: /notinterested celebrity sports")
        return

    # Join all arguments into a single phrase
    keyword = " ".join(context.args).strip()
    
    if keyword:
        add_exclusion(keyword)
        await update.message.reply_text(f"Added '{keyword}' to your exclusions.")
    else:
        await update.message.reply_text("Invalid keyword.")


async def preferences_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /preferences - shows the current interests and exclusions lists."""
    prefs = get_all_preferences()
    interests = prefs.get("interests", [])
    exclusions = prefs.get("exclusions", [])

    response = "Your Preferences\n\n"

    if interests:
        response += "Interests:\n"
        for item in interests:
            response += f"- {item}\n"
    else:
        response += "Interests: (None)\n"

    response += "\n"

    if exclusions:
        response += "Exclusions:\n"
        for item in exclusions:
            response += f"- {item}\n"
    else:
        response += "Exclusions: (None)\n"

    await update.message.reply_text(response, parse_mode="Markdown")


def main() -> None:
    if not BOT_TOKEN:
        raise RuntimeError("BOT_TOKEN not set in environment")

    app = ApplicationBuilder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("brief", brief_command))
    app.add_handler(CommandHandler("interested", interested_command))
    app.add_handler(CommandHandler("notinterested", not_interested_command))
    app.add_handler(CommandHandler("preferences", preferences_command))

    logger.info("Bot started, listening for commands...")
    app.run_polling(allowed_updates=["message"])


if __name__ == "__main__":
    main()