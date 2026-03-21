from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


DEFAULT_DB_PATH = Path("data/alerts.db")
DEFAULT_RULES_PATH = Path("prompts/default_rules.txt")


@dataclass(slots=True)
class AppConfig:
    groq_api_key: str
    groq_model: str
    kite_mcp_url: str
    kite_mcp_transport: str
    kite_auth_token: str | None
    rules_path: str
    db_path: str
    notifier: str
    telegram_bot_token: str | None
    telegram_chat_id: str | None
    smtp_host: str | None
    smtp_port: int
    smtp_username: str | None
    smtp_password: str | None
    alert_email_from: str | None
    alert_email_to: str | None

    @classmethod
    def from_env(cls) -> "AppConfig":
        groq_api_key = os.getenv("GROQ_API_KEY")
        if not groq_api_key:
            raise ValueError("GROQ_API_KEY is required.")

        return cls(
            groq_api_key=groq_api_key,
            groq_model=os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile"),
            kite_mcp_url=os.getenv("KITE_MCP_URL", "https://mcp.kite.trade/mcp"),
            kite_mcp_transport=os.getenv("KITE_MCP_TRANSPORT", "streamable_http"),
            kite_auth_token=os.getenv("KITE_AUTH_TOKEN"),
            rules_path=os.getenv("RULES_PATH", str(DEFAULT_RULES_PATH)),
            db_path=os.getenv("ALERT_DB_PATH", str(DEFAULT_DB_PATH)),
            notifier=os.getenv("ALERT_NOTIFIER", "console").lower(),
            telegram_bot_token=os.getenv("TELEGRAM_BOT_TOKEN"),
            telegram_chat_id=os.getenv("TELEGRAM_CHAT_ID"),
            smtp_host=os.getenv("SMTP_HOST"),
            smtp_port=int(os.getenv("SMTP_PORT", "587")),
            smtp_username=os.getenv("SMTP_USERNAME"),
            smtp_password=os.getenv("SMTP_PASSWORD"),
            alert_email_from=os.getenv("ALERT_EMAIL_FROM"),
            alert_email_to=os.getenv("ALERT_EMAIL_TO"),
        )
