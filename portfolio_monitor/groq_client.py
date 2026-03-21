from __future__ import annotations

import json
from typing import Any

from groq import Groq

from .prompting import (
    DEFAULT_NARRATIVE_SYSTEM_PROMPT,
    DEFAULT_SYSTEM_PROMPT,
    build_narrative_prompt,
    build_structured_prompt,
)


class GroqRuleEngine:
    def __init__(self, api_key: str, model_name: str) -> None:
        self.client = Groq(api_key=api_key)
        self.model_name = model_name

    def evaluate(self, llm_snapshot: dict[str, Any], rule_set: str) -> dict[str, Any]:
        prompt = build_structured_prompt(llm_snapshot=llm_snapshot, rule_set=rule_set)
        response = self.client.chat.completions.create(
            model=self.model_name,
            temperature=0.0,
            max_tokens=700,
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

    def generate_human_analysis(self, llm_snapshot: dict[str, Any], structured_report: dict[str, Any]) -> str:
        prompt = build_narrative_prompt(llm_snapshot=llm_snapshot, structured_report=structured_report)
        response = self.client.chat.completions.create(
            model=self.model_name,
            temperature=0.2,
            max_tokens=450,
            messages=[
                {"role": "system", "content": DEFAULT_NARRATIVE_SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ],
        )
        return (response.choices[0].message.content or "").strip()
