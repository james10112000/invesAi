from __future__ import annotations

import hashlib
from typing import Any

from dotenv import load_dotenv

from .analysis import analyze_snapshot, to_report_violations
from .config import AppConfig
from .fundamentals import enrich_holdings
from .groq_client import GroqRuleEngine
from .kite_client import KitePortfolioClient
from .notifications import NotificationEngine
from .prompting import build_llm_snapshot, load_rule_set
from .storage import AlertStore
from .utils import compact_json, hour_bucket, print_section, utc_now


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
    groq_engine = GroqRuleEngine(api_key=app_config.groq_api_key, model_name=app_config.groq_model)

    snapshot = await kite_client.fetch_portfolio_snapshot()
    snapshot_payload = snapshot.to_dict()
    snapshot_payload["enriched_holdings"] = enrich_holdings(snapshot_payload.get("holdings") or [])
    precomputed_checks = analyze_snapshot(snapshot_payload)
    snapshot_payload["precomputed_checks"] = precomputed_checks
    llm_snapshot = build_llm_snapshot(snapshot_payload)

    report = groq_engine.evaluate(llm_snapshot, rule_set)
    report["evaluated_at"] = utc_now().isoformat()
    report["snapshot"] = snapshot_payload
    report["llm_snapshot"] = llm_snapshot
    report["deterministic_summary"] = precomputed_checks

    existing_messages = {str(item.get("message", "")).strip() for item in report.get("violations", [])}
    for deterministic_violation in to_report_violations(precomputed_checks["violations"]):
        if deterministic_violation["message"] not in existing_messages:
            report.setdefault("violations", []).append(deterministic_violation)

    if precomputed_checks["violations"]:
        report["should_alert"] = True
        if report.get("overall_risk") == "low":
            report["overall_risk"] = "medium"

    report["human_readable_analysis"] = groq_engine.generate_human_analysis(llm_snapshot, report)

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
        print_section("Human Readable Analysis")
        print(report.get("human_readable_analysis", ""))
        report["alert_status"] = "not_required"

    return report
