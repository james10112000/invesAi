from __future__ import annotations

import argparse
import asyncio
import hashlib
import os
import smtplib
import sqlite3
from dataclasses import dataclass
from email.message import EmailMessage
from pathlib import Path
from typing import Any
from urllib import parse, request

from dotenv import load_dotenv

from ai_engine import GroqRuleEngine
from market_data import KitePortfolioClient
from rules import load_rule_set
from utils import compact_json, hour_bucket, json_dumps, print_section, utc_now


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


class AlertStore:
    def __init__(self, db_path: str) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _initialize(self) -> None:
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS alerts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    fingerprint TEXT NOT NULL,
                    bucket TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    report_json TEXT NOT NULL,
                    UNIQUE(fingerprint, bucket)
                )
                """
            )
            conn.commit()

    def already_sent(self, fingerprint: str, bucket: str) -> bool:
        with sqlite3.connect(self.db_path) as conn:
            row = conn.execute(
                "SELECT 1 FROM alerts WHERE fingerprint = ? AND bucket = ?",
                (fingerprint, bucket),
            ).fetchone()
        return row is not None

    def mark_sent(self, fingerprint: str, bucket: str, report: dict[str, Any]) -> None:
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                INSERT OR IGNORE INTO alerts (fingerprint, bucket, created_at, report_json)
                VALUES (?, ?, ?, ?)
                """,
                (fingerprint, bucket, utc_now().isoformat(), compact_json(report)),
            )
            conn.commit()


class NotificationEngine:
    def __init__(self, config: AppConfig) -> None:
        self.config = config

    def send(self, title: str, report: dict[str, Any]) -> None:
        if self.config.notifier == "telegram":
            self._send_telegram(title, report)
            return
        if self.config.notifier == "email":
            self._send_email(title, report)
            return
        self._send_console(title, report)

    def _send_console(self, title: str, report: dict[str, Any]) -> None:
        print_section(title)
        print(json_dumps(report))

    def _send_telegram(self, title: str, report: dict[str, Any]) -> None:
        if not self.config.telegram_bot_token or not self.config.telegram_chat_id:
            raise ValueError("Telegram notifier selected but TELEGRAM_BOT_TOKEN or TELEGRAM_CHAT_ID is missing.")

        violations = report.get("violations", [])
        lines = [title, "", report.get("portfolio_summary", "")]
        for violation in violations[:8]:
            lines.append(f"- [{violation.get('severity', 'unknown')}] {violation.get('message', '')}")
        body = "\n".join(lines)[:3900]
        endpoint = f"https://api.telegram.org/bot{self.config.telegram_bot_token}/sendMessage"
        data = parse.urlencode({"chat_id": self.config.telegram_chat_id, "text": body}).encode("utf-8")
        request.urlopen(request.Request(endpoint, data=data, method="POST"), timeout=20).read()

    def _send_email(self, title: str, report: dict[str, Any]) -> None:
        required = [
            self.config.smtp_host,
            self.config.smtp_username,
            self.config.smtp_password,
            self.config.alert_email_from,
            self.config.alert_email_to,
        ]
        if not all(required):
            raise ValueError("Email notifier selected but SMTP/email settings are incomplete.")

        message = EmailMessage()
        message["Subject"] = title
        message["From"] = self.config.alert_email_from
        message["To"] = self.config.alert_email_to
        message.set_content(json_dumps(report))

        with smtplib.SMTP(self.config.smtp_host, self.config.smtp_port, timeout=20) as smtp:
            smtp.starttls()
            smtp.login(self.config.smtp_username, self.config.smtp_password)
            smtp.send_message(message)


def build_alert_fingerprint(report: dict[str, Any]) -> str:
    normalized = {
        "overall_risk": report.get("overall_risk"),
        "violations": [
            {
                "rule_name": item.get("rule_name"),
                "severity": item.get("severity"),
                "message": item.get("message"),
            }
            for item in report.get("violations", [])
        ],
    }
    return hashlib.sha256(compact_json(normalized).encode("utf-8")).hexdigest()


async def run_once(config: AppConfig | None = None) -> dict[str, Any]:
    load_dotenv()
    app_config = config or AppConfig.from_env()
    rule_set = load_rule_set(app_config.rules_path)
    store = AlertStore(app_config.db_path)
    notifier = NotificationEngine(app_config)
    kite_client = KitePortfolioClient(
        endpoint=app_config.kite_mcp_url,
        transport=app_config.kite_mcp_transport,
        auth_token=app_config.kite_auth_token,
    )
    groq_engine = GroqRuleEngine(
        api_key=app_config.groq_api_key,
        model_name=app_config.groq_model,
    )

    snapshot = await kite_client.fetch_portfolio_snapshot()
    report = groq_engine.evaluate(snapshot.to_dict(), rule_set)
    report["evaluated_at"] = utc_now().isoformat()
    report["snapshot"] = snapshot.to_dict()

    fingerprint = build_alert_fingerprint(report)
    bucket = hour_bucket()
    should_alert = bool(report.get("should_alert")) and bool(report.get("violations"))

    if should_alert and not store.already_sent(fingerprint, bucket):
        notifier.send("Portfolio Flag Report", report)
        store.mark_sent(fingerprint, bucket, report)
        report["alert_status"] = "sent"
    elif should_alert:
        print("Alert suppressed because an identical report was already sent in the current hour.")
        report["alert_status"] = "suppressed_duplicate"
    else:
        print_section("Portfolio Status")
        print(report.get("portfolio_summary", "No issues detected."))
        report["alert_status"] = "not_required"

    return report


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Portfolio risk monitor using Kite MCP and Groq.")
    parser.add_argument("--rules-path", help="Optional rule file override.")
    parser.add_argument("--notifier", help="Override notifier: console, telegram, or email.")
    parser.add_argument("--transport", help="Override MCP transport: streamable_http or sse.")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    load_dotenv()
    config = AppConfig.from_env()

    if args.rules_path:
        config.rules_path = args.rules_path
    if args.notifier:
        config.notifier = args.notifier
    if args.transport:
        config.kite_mcp_transport = args.transport

    asyncio.run(run_once(config))


if __name__ == "__main__":
    main()
