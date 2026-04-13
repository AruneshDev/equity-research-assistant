"""FinanceBench precision@5 evaluation harness.

Measures how well the research pipeline answers known financial questions
by comparing generated memos against golden Q&A pairs.

Usage:
    python -m backend.eval.bench --provider anthropic --limit 5
    pytest tests/evals/ -v  (for test-wrapped invocation)
"""
from __future__ import annotations

import json
import logging
from pathlib import Path

from backend.models.schemas import EvalResult
from backend.providers.base import LLMProvider

logger = logging.getLogger(__name__)

GOLDEN_CASES_PATH = Path(__file__).resolve().parent.parent.parent / "tests" / "evals" / "golden_cases.json"

JUDGE_SYSTEM = """You are an impartial financial-domain judge.

Given:
- A QUESTION about a company
- The EXPECTED ANSWER (ground truth)
- The GENERATED ANSWER from an AI research memo

Determine whether the generated answer is correct.  Return ONLY valid JSON:

{
  "correct": true | false,
  "score": <float 0.0 to 1.0>,
  "reasoning": "<brief explanation>"
}

Scoring guide:
- 1.0: Fully correct with matching numbers/facts
- 0.7-0.9: Substantially correct with minor imprecision
- 0.3-0.6: Partially correct — right direction but missing key details
- 0.0-0.2: Mostly or entirely wrong

Return ONLY valid JSON."""


async def load_golden_cases(path: Path | None = None) -> list[dict]:
    """Load golden Q&A cases from disk."""
    p = path or GOLDEN_CASES_PATH
    if not p.exists():
        raise FileNotFoundError(f"Golden cases not found at {p}")
    with open(p) as f:
        return json.load(f)


async def evaluate_single(
    provider: LLMProvider,
    question: str,
    expected_answer: str,
    generated_answer: str,
    ticker: str = "",
) -> EvalResult:
    """Use LLM-as-judge to evaluate a single Q&A pair."""
    user_prompt = (
        f"QUESTION: {question}\n\n"
        f"EXPECTED ANSWER: {expected_answer}\n\n"
        f"GENERATED ANSWER: {generated_answer}\n\n"
        "Evaluate correctness."
    )

    raw = await provider.complete(system=JUDGE_SYSTEM, user=user_prompt)

    # Parse JSON
    text = raw.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1] if "\n" in text else text[3:]
    if text.endswith("```"):
        text = text[:-3]
    text = text.strip()
    if text.startswith("json"):
        text = text[4:].strip()

    try:
        result = json.loads(text)
    except json.JSONDecodeError:
        logger.warning("Failed to parse judge response for: %s", question[:60])
        result = {"correct": False, "score": 0.0, "reasoning": "Judge parse error"}

    return EvalResult(
        ticker=ticker,
        question=question,
        expected_answer=expected_answer,
        generated_answer=generated_answer,
        score=float(result.get("score", 0.0)),
        passed=bool(result.get("correct", False)),
        reasoning=result.get("reasoning", ""),
        provider=provider.provider_name(),
    )


async def run_precision_at_k(
    provider: LLMProvider,
    generated_answers: dict[str, str],
    k: int = 5,
    golden_path: Path | None = None,
) -> dict:
    """Run precision@k evaluation against golden cases.

    Args:
        provider: LLM to use as judge.
        generated_answers: Mapping of question → generated answer text.
        k: Number of top cases to measure (default 5).
        golden_path: Optional override for golden cases file.

    Returns:
        {
            "precision_at_k": float,
            "k": int,
            "total_evaluated": int,
            "passed": int,
            "results": [EvalResult, ...]
        }
    """
    cases = await load_golden_cases(golden_path)
    results: list[EvalResult] = []

    evaluated = 0
    for case in cases:
        if evaluated >= k:
            break

        question = case["question"]
        generated = generated_answers.get(question)
        if generated is None:
            continue

        result = await evaluate_single(
            provider=provider,
            question=question,
            expected_answer=case["expected_answer"],
            generated_answer=generated,
            ticker=case.get("ticker", ""),
        )
        results.append(result)
        evaluated += 1

    passed = sum(1 for r in results if r.passed)
    precision = passed / len(results) if results else 0.0

    return {
        "precision_at_k": round(precision, 4),
        "k": k,
        "total_evaluated": len(results),
        "passed": passed,
        "results": [r.model_dump() for r in results],
    }
