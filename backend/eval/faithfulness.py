"""LLM-as-judge citation faithfulness scorer."""
from __future__ import annotations

import json
import logging

from backend.providers.base import LLMProvider

logger = logging.getLogger(__name__)

JUDGE_SYSTEM = """You are an impartial judge evaluating the faithfulness of an AI-generated research memo.

For each claim in the memo, determine whether it is:
1. SUPPORTED — directly supported by the provided source material
2. PARTIALLY_SUPPORTED — loosely related but not fully grounded
3. UNSUPPORTED — not found in the source material at all

Return your evaluation as JSON:
{
  "claims": [
    {"claim": "<text>", "verdict": "SUPPORTED" | "PARTIALLY_SUPPORTED" | "UNSUPPORTED", "reasoning": "<brief explanation>"}
  ],
  "score": <float 0.0 to 1.0>,
  "summary": "<1-2 sentence overall assessment>"
}

Return ONLY valid JSON."""


async def score_faithfulness(
    provider: LLMProvider,
    memo_text: str,
    source_material: str,
) -> dict:
    """Score how faithfully the memo reflects the source material.

    Args:
        provider: LLM to use as the judge.
        memo_text: The generated research memo text.
        source_material: The raw source data the memo should be grounded in.

    Returns:
        Parsed JSON evaluation with claims, score, and summary.
    """
    user_prompt = (
        f"=== SOURCE MATERIAL ===\n{source_material[:8000]}\n\n"
        f"=== GENERATED MEMO ===\n{memo_text[:4000]}\n\n"
        "Evaluate the faithfulness of the memo to the source material."
    )

    raw = await provider.complete(system=JUDGE_SYSTEM, user=user_prompt)

    # Parse JSON response
    text = raw.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1] if "\n" in text else text[3:]
    if text.endswith("```"):
        text = text[:-3]
    text = text.strip()
    if text.startswith("json"):
        text = text[4:].strip()

    try:
        return json.loads(text)
    except json.JSONDecodeError:
        logger.warning("Failed to parse faithfulness evaluation as JSON")
        return {"claims": [], "score": 0.0, "summary": "Evaluation parse error"}
