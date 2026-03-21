from __future__ import annotations

import json
from typing import Any

from groq import Groq

from .prompting import DEFAULT_SYSTEM_PROMPT, build_structured_prompt


class GroqRuleEngine:
    def __init__(self, api_key: str, model_name: str) -> None:
        self.client = Groq(api_key=api_key)
        self.model_name = model_name

    def evaluate(self, portfolio_snapshot: dict[str, Any], rule_set: str) -> dict[str, Any]:
        prompt = build_structured_prompt(portfolio_snapshot=portfolio_snapshot, rule_set=rule_set)
        response = self.client.chat.completions.create(
            model=self.model_name,
            temperature=0.0,
            max_tokens=900,
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": DEFAULT_SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ],
        )
        content = response.choices[0].message.content or "{}"
        parsed = json.loads(content)
        parsed.setdefault("violations", [])
        parsed.setdefault("should_alert", False)
        parsed.setdefault("overall_risk", "low")
        parsed.setdefault("portfolio_summary", "No summary returned.")
        parsed.setdefault("confidence", 0.0)
        return parsed

    def generate_human_analysis(self, portfolio_snapshot: dict[str, Any], structured_report: dict[str, Any]) -> str:
        prompt = (
            "Write a concise human-readable portfolio monitoring note.\n"
            "Use the live portfolio snapshot, Yahoo fundamentals enrichment, deterministic checks, and final structured flags.\n"
            "Keep it practical and investor-friendly.\n\n"
            f"Portfolio Snapshot JSON:\n{portfolio_snapshot}\n\n"
            f"Structured Flag Report JSON:\n{structured_report}\n\n"
            "Respond in markdown with these sections:\n"
            "1. Overall View\n"
            "2. Key Flags\n"
            "3. Fundamental Takeaways\n"
            "4. Suggested Next Checks\n"
        )
        response = self.client.chat.completions.create(
            model=self.model_name,
            temperature=0.2,
            max_tokens=700,
            messages=[
                {"role": "system", "content": "You are a cautious portfolio analyst. Be clear, concrete, and avoid hype. Do not fabricate missing data."},
                {"role": "user", "content": prompt},
            ],
        )
        return (response.choices[0].message.content or "").strip()
