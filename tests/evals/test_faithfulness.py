"""Citation faithfulness evaluation harness.

Uses LLM-as-judge to score how faithfully generated memos cite source material.
Run with: pytest tests/evals/test_faithfulness.py -v
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from backend.eval.faithfulness import score_faithfulness
from tests.mock_provider import MockProvider

GOLDEN_CASES_PATH = Path(__file__).parent / "golden_cases.json"

MOCK_JUDGE_RESPONSE = json.dumps({
    "claims": [
        {
            "claim": "Revenue was $35.1 billion",
            "verdict": "SUPPORTED",
            "reasoning": "Directly stated in the source material",
        },
        {
            "claim": "Gross margin expanded to 75%",
            "verdict": "SUPPORTED",
            "reasoning": "Consistent with reported figures",
        },
        {
            "claim": "Company is well positioned for growth",
            "verdict": "PARTIALLY_SUPPORTED",
            "reasoning": "Implied by trends but not explicitly stated",
        },
    ],
    "score": 0.85,
    "summary": "The memo is largely faithful to the source material with minor extrapolation.",
})


class TestFaithfulnessScorer:
    """Test the faithfulness scoring pipeline with MockProvider."""

    @pytest.mark.asyncio
    async def test_score_returns_valid_structure(self):
        provider = MockProvider(response_text=MOCK_JUDGE_RESPONSE)
        result = await score_faithfulness(
            provider=provider,
            memo_text="NVIDIA revenue was $35.1B with 75% gross margin. Well positioned for growth.",
            source_material="Q3 2024 revenue: $35.1B. Gross margin: 75%. Operating income: $21.9B.",
        )

        assert "claims" in result
        assert "score" in result
        assert "summary" in result
        assert isinstance(result["score"], float)
        assert 0.0 <= result["score"] <= 1.0
        assert len(result["claims"]) == 3

    @pytest.mark.asyncio
    async def test_score_handles_bad_json(self):
        provider = MockProvider(response_text="Not valid JSON")
        result = await score_faithfulness(
            provider=provider,
            memo_text="Some memo",
            source_material="Some source",
        )

        assert result["score"] == 0.0
        assert "error" in result["summary"].lower() or "parse" in result["summary"].lower()


class TestGoldenCases:
    """Verify golden test cases file is valid and well-formed."""

    def test_golden_cases_load(self):
        assert GOLDEN_CASES_PATH.exists(), "golden_cases.json not found"
        with open(GOLDEN_CASES_PATH) as f:
            cases = json.load(f)
        assert isinstance(cases, list)
        assert len(cases) >= 5

    def test_golden_cases_schema(self):
        with open(GOLDEN_CASES_PATH) as f:
            cases = json.load(f)
        for case in cases:
            assert "ticker" in case
            assert "question" in case
            assert "expected_answer" in case
            assert "source" in case
            assert "category" in case
