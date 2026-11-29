# News Summary Bot 📰

An automated news aggregation and summarization tool that fetches news from Google News RSS feeds, summarizes articles using Google's Gemini AI, scores source reliability, and generates reports — available as a desktop GUI, a web interface, or a CLI tool.

## Features

- **Global or country-specific news** — pulls from Google News RSS for a worldwide feed or any of 40+ supported countries
- **AI summarization** — each article is condensed into a concise, neutral 3-sentence summary in Turkish using Gemini (`gemini-flash-latest`)
- **Source reliability scoring** — known outlets get a pre-defined trust score (0–100); unknown sources are scored by the AI and cached for a month
- **Topic tracking** — follow specific topics (e.g. "earthquake", "inflation") and get notified of new developments every run, with an explicit "no update" note when nothing new is found
- **Duplicate removal** — the same story reported by multiple outlets is deduplicated by title
- **Parallel summarization** — articles are summarized concurrently for speed, with graceful handling of API quota/rate-limit errors
- **Favorites** — save articles for later reference (desktop app)
- **Three interfaces**:
  - 🖥️ Desktop GUI (Tkinter) with light/dark themes, search, favorites and tracked topics
  - 🌐 Flask web UI for running the bot and browsing past reports in the browser
  - ⌨️ CLI / terminal mode for scripting and scheduled runs
- **HTML & TXT reports** — every run saves a styled HTML report plus a plain-text version
- **Scheduler** — optional background job that runs the bot automatically every 6 hours

## Project Structure

| File | Purpose |
|---|---|
| `main.py` | Entry point — launches the desktop app by default, or runs once in `--terminal` / `--cli` mode |
| `bot_core.py` | Shared workflow: fetch → deduplicate → limit → parallel summarize → report; also handles favorites |
| `scraper.py` | Fetches and parses Google News RSS feeds (global, per-country, and topic search) |
| `ai_ozetleyici.py` | Gemini API wrapper for summarization, with quota/rate-limit handling |
| `kaynak_guvenilirlik.py` | Computes and caches a reliability score per news source |
| `rapor.py` | Generates the `.txt` and `.html` reports |
| `takip.py` | Manages the list of tracked topics and checks them for new developments |
| `masaustu_app.py` | Tkinter desktop application |
| `app.py` | Flask web application |
| `zamanlayici.py` | Scheduler that runs the bot every 6 hours |

## Requirements

- Python 3.10+
- A [Google Gemini API key](https://aistudio.google.com/apikey)

## Installation

1. **Clone the repository** and create a virtual environment (recommended):
   ```bash
   python -m venv venv
   # Windows
   venv\Scripts\activate
   # macOS / Linux
   source venv/bin/activate
   ```

2. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

3. **Configure your environment:**
   ```bash
   cp .env.example .env
   ```
   Then edit `.env` and fill in:
   ```
   GEMINI_API_KEY=your_gemini_api_key_here
   FLASK_SECRET_KEY=a_long_random_value   # optional, used by the web UI
   FLASK_DEBUG=0                          # keep at 0 in production
   ```

   > ⚠️ **Never commit your `.env` file.** It's already excluded via `.gitignore`. If a real API key has ever been committed or shared, revoke it and generate a new one immediately.

## Usage

### Desktop app (default)
```bash
python main.py
```
Opens the Tkinter GUI with tabs for News, Favorites, Tracked Topics, Reports and Logs.

### Terminal / CLI mode (no window)
```bash
python main.py --terminal
```
Runs once, logs progress to the console, and saves a report — useful for scripts and scheduled jobs.

### Web interface
```bash
python app.py
```
Then open [http://127.0.0.1:5000](http://127.0.0.1:5000) in your browser.

### Automatic scheduler (every 6 hours)
```bash
python zamanlayici.py
```

## How It Works

1. News items are fetched from Google News RSS (global topic feed or a specific country's feed).
2. Duplicate stories from different outlets are filtered out by normalized title.
3. The list is optionally capped (default 25 articles) to save on API quota.
4. Each article is summarized in parallel via the Gemini API, and its source is scored for reliability.
5. Any topics in your tracked list are searched for separately, filtered for relevance, and summarized.
6. Everything is compiled into timestamped `.html` and `.txt` reports under `raporlar/`.

## Notes on Reliability Scores

Source reliability percentages are a **rough, non-scientific estimate** based on general editorial reputation (hand-set for well-known outlets, AI-estimated for others) and are intended for comparison/informational purposes only — not a certified fact-check rating.

## License

No license specified — add one if you intend to distribute this project.
