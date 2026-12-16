"""Step 3: the LLM that translates English -> SQL (+ chart suggestion).

The engine depends only on the tiny `LLM` protocol, so any provider (or a
deterministic stub in tests) can be plugged in.
"""
from __future__ import annotations

import json
import os
import re
from typing import Protocol

SYSTEM_PROMPT = """You are an expert data analyst who writes SQLite SQL.
You are given a database schema with sample rows. Answer the user's question with ONE read-only SELECT query.

Rules:
- Use only tables/columns that exist in the schema. Never invent columns.
- Read-only: SELECT (CTEs allowed). Never INSERT/UPDATE/DELETE/DROP/ALTER/PRAGMA.
- Today's date is {today}. Use SQLite date functions (date('now'), strftime) for relative periods like "last month".
- Give columns readable aliases. Add ORDER BY and a sensible LIMIT (<= 200) when ranking.
- Revenue = SUM(quantity * unit_price) from order_items unless told otherwise; exclude cancelled orders for revenue.

Respond with ONLY a JSON object, no prose:
{{"sql": "<query>", "chart": "bar|line|pie|scatter|table", "x": "<column for x axis or null>", "y": "<numeric column or null>", "title": "<short chart title>"}}
Chart guide: line for trends over time, bar for category comparisons/rankings, pie for <=6 category shares, scatter for two numeric columns, table when a chart does not make sense.
"""


class LLM(Protocol):
    def complete(self, system: str, messages: list[dict]) -> str: ...


class AnthropicLLM:
    def __init__(self, model: str | None = None, api_key: str | None = None):
        import anthropic

        self.client = anthropic.Anthropic(api_key=api_key or os.environ.get("ANTHROPIC_API_KEY"))
        self.model = model or os.environ.get("ASK_YOUR_DATA_MODEL", "claude-sonnet-5-5")

    def complete(self, system: str, messages: list[dict]) -> str:
        resp = self.client.messages.create(
            model=self.model, max_tokens=1024, temperature=0, system=system, messages=messages
        )
        return "".join(b.text for b in resp.content if getattr(b, "type", "") == "text")


def parse_llm_json(text: str) -> dict:
    """Extract the JSON object from a model reply (tolerates ```json fences)."""
    text = text.strip()
    fence = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
    if fence:
        text = fence.group(1).strip()
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end == -1:
        raise ValueError("Model reply did not contain a JSON object.")
    data = json.loads(text[start : end + 1])
    if "sql" not in data:
        raise ValueError("Model reply is missing the 'sql' field.")
    return data
