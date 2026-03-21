# Kite Portfolio Risk Monitor

Background Python service that pulls a Zerodha portfolio through Kite MCP, enriches holdings with Yahoo Finance fundamentals, evaluates deterministic and natural-language rules, and emits a deduplicated flag report.

## Project layout

- `main.py`: thin CLI entrypoint
- `modal_app.py`: Modal cron entrypoint
- `portfolio_monitor/config.py`: environment-driven app config
- `portfolio_monitor/kite_client.py`: Kite MCP ingestion
- `portfolio_monitor/fundamentals.py`: Yahoo Finance enrichment
- `portfolio_monitor/analysis.py`: deterministic arithmetic and fundamental checks
- `portfolio_monitor/prompting.py`: rule loading and LLM prompts
- `portfolio_monitor/groq_client.py`: Groq structured + narrative generation
- `portfolio_monitor/storage.py`: SQLite alert dedupe
- `portfolio_monitor/notifications.py`: console / Telegram / email delivery
- `portfolio_monitor/service.py`: orchestration pipeline

## What it does

- Fetches `holdings`, `positions`, and `margins` from `https://mcp.kite.trade/mcp`.
- Enriches holdings with Yahoo Finance fundamentals like P/E, PEG, ROE, debt/equity, sector, and recent news.
- Runs deterministic arithmetic and concentration checks before the LLM step.
- Sends the raw portfolio snapshot and a rule file to Groq for structured evaluation.
- Produces a second Groq pass for a human-readable portfolio note.
- Prints a console report by default, with optional Telegram or SMTP email alerts.
- Uses SQLite to suppress duplicate alerts within the same UTC hour.
- Includes a Modal cron entrypoint for 30-minute scheduled runs.

## Environment variables

Create a `.env` file from `.env.example` and fill in the secrets:

- `GROQ_API_KEY`
- `GROQ_MODEL` default: `llama-3.3-70b-versatile`
- `KITE_MCP_URL` default: `https://mcp.kite.trade/mcp`
- `KITE_MCP_TRANSPORT` default: `streamable_http`
- `KITE_AUTH_TOKEN` optional bearer token if Zerodha requires it
- `RULES_PATH` default: `prompts/default_rules.txt`
- `ALERT_DB_PATH` default: `data/alerts.db`
- `ALERT_NOTIFIER` one of `console`, `telegram`, `email`

Telegram:

- `TELEGRAM_BOT_TOKEN`
- `TELEGRAM_CHAT_ID`

Email:

- `SMTP_HOST`
- `SMTP_PORT`
- `SMTP_USERNAME`
- `SMTP_PASSWORD`
- `ALERT_EMAIL_FROM`
- `ALERT_EMAIL_TO`

## Local run

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

Optional overrides:

```bash
python main.py --transport sse --notifier console --rules-path prompts/default_rules.txt
```

## Modal deployment

1. Create a Modal secret named `portfolio-monitor-secrets` with the same environment variables.
2. Deploy:

```bash
modal deploy modal_app.py
```

3. The `scheduled_monitor` function runs every 30 minutes via cron.
4. Alert dedupe state is persisted in a Modal Volume named `portfolio-monitor-state`.

## Notes

- This project only evaluates risk rules and sends alerts; it does not place trades.
- The dedupe window is per UTC hour so repeated runs do not spam the same alert.
- The MCP tool names are assumed to be `get_holdings`, `get_positions`, and `get_margins`. If Zerodha exposes different names, update them in `market_data.py`.
- Yahoo Finance enrichment is best-effort. If a symbol cannot be mapped or Yahoo has missing coverage, the monitor still runs with whatever data is available.
