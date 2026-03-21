# Kite Portfolio Risk Monitor

Background Python service that pulls a Zerodha portfolio through Kite MCP, evaluates natural-language risk rules with Groq, and emits a deduplicated flag report.

## What it does

- Fetches `holdings`, `positions`, and `margins` from `https://mcp.kite.trade/mcp`.
- Sends the raw portfolio snapshot and a rule file to Groq for structured evaluation.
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
