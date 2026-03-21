from __future__ import annotations

import json
from typing import Any

from groq import Groq

from rules import DEFAULT_SYSTEM_PROMPT, build_user_prompt


class GroqRuleEngine:
    def __init__(self, api_key: str, model_name: str) -> None:
        self.client = Groq(api_key=api_key)
        self.model_name = model_name

    def evaluate(self, portfolio_snapshot: dict[str, Any], rule_set: str) -> dict[str, Any]:
        prompt = build_user_prompt(portfolio_snapshot=portfolio_snapshot, rule_set=rule_set)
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
