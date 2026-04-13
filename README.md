# Personal Daily News Brief Bot

A Telegram bot designed to deliver a curated, user-controlled daily news brief. Unlike algorithmic feeds that trap users in echo chambers, this bot allows you to define your own interests and receive a concise summary of the news that matters to you.

## Features

- **User-Controlled Curation**: You decide what is important. No black-box algorithms deciding your news cycle.
- **Daily Briefing**: Get a concise summary of the latest news delivered directly to your Telegram.
- **Interest Management**: Easily add or remove topics of interest via simple commands.

## Commands

| Command | Description |
| :--- | :--- |
| `/brief` | Triggers the generation and delivery of your personalized daily news brief. |
| `/interested <topic>` | Adds a new topic or keyword to your interest list. |
| `/notinterested <topic>` | Removes a topic from your interests or marks it to be filtered out. |
| `/preferences` | Displays your current news preferences and settings. |

## How It Works

1.  **Data Fetching**: The bot gathers news from high-quality RSS feeds (including BBC, The Guardian, Al Jazeera, Irish Times, and AP) and supplements this with real-time information from Perplexity Discover.
2.  **Intelligent Clustering**: Fetched content is processed using **Groq's llama-4-scout** model to cluster related stories and identify key themes.
3.  **Delivery**: The bot generates a structured, easy-to-read news brief formatted with Telegram HTML and sends it to your chat.

## Setup Instructions

### Prerequisites

- Python 3.10 or higher
- A Telegram Bot Token (from [@BotFather](https://t.me/botfather))
- API Keys for Groq and Tavily

### Installation

1.  **Clone the repository**:
    ```bash
    git clone <repository-url>
    cd telegram_bot_simple
    ```

2.  **Create a virtual environment**:
    ```bash
    python -m venv .venv
    source .venv/bin/activate  # On macOS/Linux
    # or
    .venv\Scripts\activate     # On Windows
    ```

3.  **Install dependencies**:
    ```bash
    pip install -r requirements.txt
    ```

4.  **Configure Environment Variables**:
    Create a `.env` file in the root directory and add your credentials:
    ```env
    GROQ_API_KEY=your_groq_api_key_here
    TAVILY_API_KEY=your_tavily_api_key_here
    BOT_TOKEN=your_telegram_bot_token_here
    CHAT_ID=your_personal_telegram_chat_id_here
    ```

## Running the Bot

To start the bot, ensure your virtual environment is active and run:

```bash
python main.py
```

## Environment Variables

| Variable | Description |
| :--- | :--- |
| `GROQ_API_KEY` | Your API key for accessing Groq's high-speed inference models. |
| `TAVILY_API_KEY` | Your API key for Tavily search capabilities. |
| `BOT_TOKEN` | The unique token provided by Telegram's @BotFather. |
| `CHAT_ID` | Your unique Telegram user ID to ensure the bot sends briefs to you. |

## Project Structure

- `main.py`: The entry point of the application; handles the Telegram bot polling loop.
- `fetch.py`: Logic for fetching news from RSS feeds and external search APIs.
- `summarise.py`: Handles the AI processing, clustering, and summary generation via Groq.
- `deliver.py`: Man-in-the-middle for formatting and sending the final HTML brief to Telegram.
- `preferences.py`: Manages user interest settings and data persistence.
- `requirements.txt`: List of Python dependencies required to run the bot.
