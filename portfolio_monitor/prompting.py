from __future__ import annotations

from pathlib import Path


DEFAULT_RULESET_PATH = Path(__file__).resolve().parent.parent / "prompts" / "default_rules.txt"

DEFAULT_SYSTEM_PROMPT = """You are a portfolio risk monitor for an Indian retail trading account.
You analyze holdings, positions, and margin data. You do not place trades.
Return only valid JSON matching the requested schema."""


def load_rule_set(path: str | None = None) -> str:
    file_path = Path(path) if path else DEFAULT_RULESET_PATH
    return file_path.read_text(encoding="utf-8").strip()


def build_structured_prompt(portfolio_snapshot: dict, rule_set: str) -> str:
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
        "Evaluate the portfolio snapshot against the rule set.\n"
        "Be strict, deterministic, and concise.\n"
        "Precomputed arithmetic checks are included under precomputed_checks; use them, but also review the raw data.\n"
        "Set should_alert to true if either the arithmetic checks or your own review shows a meaningful violation.\n"
        "If nothing is wrong, return an empty violations list, overall_risk=low, and should_alert=false.\n\n"
        f"Rule Set:\n{rule_set}\n\n"
        f"Portfolio Snapshot JSON:\n{portfolio_snapshot}\n\n"
        f"Response JSON Schema:\n{schema}"
    )
