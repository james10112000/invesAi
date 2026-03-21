from __future__ import annotations

from pathlib import Path
from typing import Any

from .utils import compact_json


DEFAULT_RULESET_PATH = Path(__file__).resolve().parent.parent / "prompts" / "default_rules.txt"

DEFAULT_SYSTEM_PROMPT = """You are a portfolio risk monitor for an Indian retail trading account.
You analyze holdings, positions, and margin data. You do not place trades.
Return only valid JSON matching the requested schema."""

DEFAULT_NARRATIVE_SYSTEM_PROMPT = """You are a cautious portfolio analyst.
Be clear, concrete, conservative, and concise.
Do not fabricate missing data.
Keep the output practical and compact."""


def load_rule_set(path: str | None = None) -> str:
    file_path = Path(path) if path else DEFAULT_RULESET_PATH
    return file_path.read_text(encoding="utf-8").strip()


def _to_float(value: Any, default: float = 0.0) -> float:
    if value in (None, "", False):
        return default
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _pick_text(record: dict[str, Any], *keys: str, default: str = "") -> str:
    for key in keys:
        value = record.get(key)
        if value not in (None, ""):
            return str(value)
    return default


def _pick_number(record: dict[str, Any], *keys: str, default: float = 0.0) -> float:
    for key in keys:
        if key in record and record.get(key) not in (None, ""):
            return _to_float(record.get(key), default)
    return default


def _truncate_text(value: str, max_length: int = 80) -> str:
    normalized = " ".join(str(value).split())
    if len(normalized) <= max_length:
        return normalized
    return normalized[: max_length - 3] + "..."


def _holding_sort_key(record: dict[str, Any]) -> float:
    value = record.get("value")
    if value not in (None, ""):
        return _to_float(value)
    quantity = _pick_number(record, "quantity", "t1_quantity")
    price = _pick_number(record, "current_price", "last_price", "average_price", "close_price")
    return quantity * price


def _position_sort_key(record: dict[str, Any]) -> float:
    quantity = abs(_pick_number(record, "quantity"))
    last_price = _pick_number(record, "last_price", "average_price", "close_price")
    pnl = abs(_pick_number(record, "pnl", "m2m"))
    return max(quantity * last_price, pnl)


def build_llm_snapshot(snapshot: dict[str, Any]) -> dict[str, Any]:
    enriched_holdings = list(snapshot.get("enriched_holdings") or [])
    positions_raw = snapshot.get("positions") or []

    if isinstance(positions_raw, dict):
        flattened_positions: list[dict[str, Any]] = []
        for value in positions_raw.values():
            if isinstance(value, list):
                flattened_positions.extend(item for item in value if isinstance(item, dict))
    else:
        flattened_positions = [item for item in positions_raw if isinstance(item, dict)]

    sorted_holdings = sorted(enriched_holdings, key=_holding_sort_key, reverse=True)
    sorted_positions = sorted(flattened_positions, key=_position_sort_key, reverse=True)

    compact_holdings = [
        {
            "symbol": _pick_text(item, "tradingsymbol", "stock", "symbol"),
            "exchange": _pick_text(item, "exchange"),
            "quantity": _pick_number(item, "quantity", "t1_quantity"),
            "current_price": _pick_number(item, "current_price", "last_price", "average_price"),
            "pe_ratio": _pick_number(item, "pe_ratio"),
            "peg_ratio": _pick_number(item, "peg_ratio"),
            "roe": _pick_number(item, "roe"),
            "debt_to_equity": _pick_number(item, "debt_to_equity"),
            "sector": _pick_text(item, "sector"),
            "recommendation": _pick_text(item, "recommendation"),
            "recent_news": _truncate_text(_pick_text(item, "recent_news", default=""), max_length=90),
        }
        for item in sorted_holdings
    ]

    compact_positions = [
        {
            "symbol": _pick_text(item, "tradingsymbol", "stock", "symbol"),
            "quantity": _pick_number(item, "quantity"),
            "last_price": _pick_number(item, "last_price", "average_price", "close_price"),
            "pnl": _pick_number(item, "pnl", "m2m"),
            "product": _pick_text(item, "product"),
        }
        for item in sorted_positions
    ]

    margins = snapshot.get("margins") if isinstance(snapshot.get("margins"), dict) else {}
    compact_margins = {
        "available_cash": _pick_number(margins, "available_cash", "net", "available_margin", "live_balance"),
        "utilised_debits": _pick_number(margins, "utilised_debits", "span", "used", "debits"),
    }

    return {
        "fetched_at": snapshot.get("fetched_at"),
        "source": snapshot.get("source"),
        "portfolio_counts": {
            "holdings": len(enriched_holdings),
            "positions": len(flattened_positions),
        },
        "holdings": compact_holdings,
        "positions": compact_positions,
        "margins": compact_margins,
        "precomputed_checks": snapshot.get("precomputed_checks", {}),
    }


def build_structured_prompt(llm_snapshot: dict[str, Any], rule_set: str) -> str:
    schema = """
{
  "portfolio_summary": "short plain-English summary",
  "overall_risk": "low | medium | high | critical",
  "violations": [
    {
      "rule_name": "string",
      "severity": "low | medium | high | critical",
      "message": "what was violated and why",
      "evidence": ["bullet point", "bullet point"],
      "recommended_action": "short action"
    }
  ],
  "should_alert": true,
  "confidence": 0.0
}
""".strip()

    return (
        "Evaluate this compact portfolio monitoring snapshot against the rule set.\n"
        "Use precomputed_checks as strong evidence.\n"
        "Focus only on material, review-worthy risks.\n"
        "If nothing meaningful is wrong, return no violations and should_alert=false.\n"
        "Keep evidence short and concrete.\n\n"
        f"Rule Set:\n{rule_set}\n\n"
        f"Compact Portfolio Snapshot JSON:\n{compact_json(llm_snapshot)}\n\n"
        f"Response JSON Schema:\n{schema}"
    )


def build_narrative_prompt(llm_snapshot: dict[str, Any], structured_report: dict[str, Any]) -> str:
    narrative_input = {
        "portfolio_snapshot": llm_snapshot,
        "structured_report": {
            "portfolio_summary": structured_report.get("portfolio_summary"),
            "overall_risk": structured_report.get("overall_risk"),
            "violations": structured_report.get("violations", [])[:8],
            "confidence": structured_report.get("confidence"),
        },
    }
    return (
        "Write a concise human-readable portfolio monitoring note.\n"
        "Use only the supplied facts.\n"
        "Do not repeat every field.\n"
        "Prefer short, useful observations.\n"
        "Use markdown with these sections exactly:\n"
        "1. Overall View\n"
        "2. Key Flags\n"
        "3. Fundamental Takeaways\n"
        "4. Suggested Next Checks\n\n"
        f"Input JSON:\n{compact_json(narrative_input)}"
    )
