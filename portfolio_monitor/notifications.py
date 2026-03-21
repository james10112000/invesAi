from __future__ import annotations

import smtplib
from email.message import EmailMessage
from urllib import parse, request

from .config import AppConfig
from .utils import json_dumps, print_section


class NotificationEngine:
    def __init__(self, config: AppConfig) -> None:
        self.config = config

    def send(self, title: str, report: dict) -> None:
        if self.config.notifier == "telegram":
            self._send_telegram(title, report)
            return
        if self.config.notifier == "email":
            self._send_email(title, report)
            return
        self._send_console(title, report)

    def _send_console(self, title: str, report: dict) -> None:
        print_section(title)
        print(json_dumps(report))
        analysis = str(report.get("human_readable_analysis", "")).strip()
        if analysis:
            print_section("Human Readable Analysis")
            print(analysis)

    def _send_telegram(self, title: str, report: dict) -> None:
        if not self.config.telegram_bot_token or not self.config.telegram_chat_id:
            raise ValueError("Telegram notifier selected but TELEGRAM_BOT_TOKEN or TELEGRAM_CHAT_ID is missing.")
        violations = report.get("violations", [])
        lines = [title, "", report.get("portfolio_summary", "")]
        for violation in violations[:8]:
            lines.append(f"- [{violation.get('severity', 'unknown')}] {violation.get('message', '')}")
        analysis = str(report.get("human_readable_analysis", "")).strip()
        if analysis:
            lines.extend(["", analysis[:1500]])
        body = "\n".join(lines)[:3900]
        endpoint = f"https://api.telegram.org/bot{self.config.telegram_bot_token}/sendMessage"
        data = parse.urlencode({"chat_id": self.config.telegram_chat_id, "text": body}).encode("utf-8")
        request.urlopen(request.Request(endpoint, data=data, method="POST"), timeout=20).read()

    def _send_email(self, title: str, report: dict) -> None:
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
        analysis = str(report.get("human_readable_analysis", "")).strip()
        body = json_dumps(report)
        if analysis:
            body = f"{analysis}\n\nFull JSON report:\n{body}"
        message.set_content(body)
        with smtplib.SMTP(self.config.smtp_host, self.config.smtp_port, timeout=20) as smtp:
            smtp.starttls()
            smtp.login(self.config.smtp_username, self.config.smtp_password)
            smtp.send_message(message)
