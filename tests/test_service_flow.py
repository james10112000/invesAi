from __future__ import annotations

import asyncio
import unittest
from pathlib import Path
from uuid import uuid4
from unittest.mock import patch

from portfolio_monitor.config import AppConfig
from portfolio_monitor.kite_client import PortfolioSnapshot
from portfolio_monitor.service import run_once


class FakeGroqRuleEngine:
    def __init__(self, api_key: str, model_name: str) -> None:
        self.api_key = api_key
        self.model_name = model_name

    def evaluate(self, portfolio_snapshot: dict, rule_set: str) -> dict:
        return {
            "portfolio_summary": "Concentrated portfolio with valuation and leverage concerns.",
            "overall_risk": "high",
            "violations": [
                {
                    "rule_name": "LLMReview",
                    "severity": "high",
                    "message": "The portfolio is concentrated in one technology stock.",
                    "evidence": ["Allocation appears too high in one symbol."],
                    "recommended_action": "Reduce single-stock concentration.",
                }
            ],
            "should_alert": True,
            "confidence": 0.93,
        }

    def generate_human_analysis(self, portfolio_snapshot: dict, structured_report: dict) -> str:
        return (
            "## Overall View\n"
            "The portfolio is concentrated and carries elevated risk.\n\n"
            "## Key Flags\n"
            "- Single-stock concentration\n"
            "- Weak profitability in one holding\n"
        )


class FakeNotificationEngine:
    sent_reports: list[tuple[str, dict]] = []

    def __init__(self, config: AppConfig) -> None:
        self.config = config

    def send(self, title: str, report: dict) -> None:
        self.__class__.sent_reports.append((title, report))


class ServiceFlowTests(unittest.TestCase):
    def setUp(self) -> None:
        FakeNotificationEngine.sent_reports = []
        self.db_path = str(Path("data") / f"test_alerts_{uuid4().hex}.db")
        self.rules_path = str(Path("prompts/default_rules.txt"))
        self.config = AppConfig(
            groq_api_key="test-key",
            groq_model="test-model",
            kite_mcp_url="https://example.test/mcp",
            kite_mcp_transport="streamable_http",
            kite_auth_token=None,
            rules_path=self.rules_path,
            db_path=self.db_path,
            notifier="console",
            telegram_bot_token=None,
            telegram_chat_id=None,
            smtp_host=None,
            smtp_port=587,
            smtp_username=None,
            smtp_password=None,
            alert_email_from=None,
            alert_email_to=None,
        )

    def tearDown(self) -> None:
        db_file = Path(self.db_path)
        if db_file.exists():
            try:
                db_file.unlink()
            except PermissionError:
                pass

    def _fake_snapshot(self) -> PortfolioSnapshot:
        return PortfolioSnapshot(
            holdings=[
                {
                    "tradingsymbol": "TCS",
                    "exchange": "NSE",
                    "quantity": 10,
                    "average_price": 4000,
                },
                {
                    "tradingsymbol": "INFY",
                    "exchange": "NSE",
                    "quantity": 2,
                    "average_price": 1500,
                },
            ],
            positions=[
                {
                    "tradingsymbol": "NIFTY24APR",
                    "quantity": 100,
                    "last_price": 250,
                    "pnl": -3000,
                }
            ],
            margins={
                "available_cash": 4000,
                "utilised_debits": 3800,
            },
            fetched_at="2026-03-21T00:00:00+00:00",
            source="mock",
        )

    def _fake_enrichment(self, holdings: list[dict]) -> list[dict]:
        enriched: list[dict] = []
        for item in holdings:
            symbol = item["tradingsymbol"]
            current_price = 4300 if symbol == "TCS" else 1600
            pe_ratio = 45 if symbol == "TCS" else 24
            roe = 24 if symbol == "TCS" else 8
            debt_to_equity = 40 if symbol == "TCS" else 15
            sector = "Technology"
            enriched.append(
                {
                    **item,
                    "current_price": current_price,
                    "pe_ratio": pe_ratio,
                    "peg_ratio": 2.0,
                    "roe": roe,
                    "debt_to_equity": debt_to_equity,
                    "sector": sector,
                    "recent_news": "Mock news headline",
                    "fundamentals_source": "mock",
                }
            )
        return enriched

    def test_run_once_sends_alert_and_persists_dedupe(self) -> None:
        async def fake_fetch(_self) -> PortfolioSnapshot:
            return self._fake_snapshot()

        with (
            patch("portfolio_monitor.service.KitePortfolioClient.fetch_portfolio_snapshot", new=fake_fetch),
            patch("portfolio_monitor.service.enrich_holdings", new=self._fake_enrichment),
            patch("portfolio_monitor.service.GroqRuleEngine", new=FakeGroqRuleEngine),
            patch("portfolio_monitor.service.NotificationEngine", new=FakeNotificationEngine),
        ):
            first_report = asyncio.run(run_once(self.config))
            second_report = asyncio.run(run_once(self.config))

        self.assertEqual(first_report["alert_status"], "sent")
        self.assertEqual(second_report["alert_status"], "suppressed_duplicate")
        self.assertEqual(len(FakeNotificationEngine.sent_reports), 1)
        self.assertTrue(first_report["violations"])
        self.assertEqual(first_report["snapshot"]["enriched_holdings"][0]["fundamentals_source"], "mock")
        self.assertEqual(len(first_report["llm_snapshot"]["holdings"]), 2)
        self.assertEqual(len(first_report["llm_snapshot"]["positions"]), 1)
        self.assertIn("human_readable_analysis", first_report)
        self.assertGreater(first_report["deterministic_summary"]["fundamental_score"], 0)

    def test_run_once_merges_deterministic_violations(self) -> None:
        async def fake_fetch(_self) -> PortfolioSnapshot:
            return self._fake_snapshot()

        with (
            patch("portfolio_monitor.service.KitePortfolioClient.fetch_portfolio_snapshot", new=fake_fetch),
            patch("portfolio_monitor.service.enrich_holdings", new=self._fake_enrichment),
            patch("portfolio_monitor.service.GroqRuleEngine", new=FakeGroqRuleEngine),
            patch("portfolio_monitor.service.NotificationEngine", new=FakeNotificationEngine),
        ):
            report = asyncio.run(run_once(self.config))

        violation_messages = {item["message"] for item in report["violations"]}
        self.assertIn("The portfolio is concentrated in one technology stock.", violation_messages)
        self.assertTrue(any("exceeds 25% of portfolio" in message for message in violation_messages))
        self.assertTrue(any("Utilised margin" in message for message in violation_messages))


if __name__ == "__main__":
    unittest.main()
