"""Live smoke test for the Bedrock provider.

Requires either BEDROCK_API_KEY or AWS_ACCESS_KEY_ID+SECRET in .env.
Skipped automatically when no credentials are configured.

Run explicitly:
    pytest tests/integration/test_bedrock_live.py -v -s
"""
from __future__ import annotations

import httpx
import pytest

from backend.config import get_settings
from backend.providers import get_provider


def _has_bedrock_credentials() -> bool:
    s = get_settings()
    return bool(
        s.bedrock_api_key
        or (s.aws_access_key_id and s.aws_secret_access_key)
    )


skip_no_creds = pytest.mark.skipif(
    not _has_bedrock_credentials(),
    reason="No Bedrock credentials configured — skipping live Bedrock test",
)


def _skip_on_model_access_error(exc: httpx.HTTPStatusError) -> None:
    """Skip the test when AWS returns 404 due to incomplete model-access form."""
    body = exc.response.text
    if exc.response.status_code in (404, 403) and "use case details" in body.lower():
        pytest.skip("Model access form not yet approved — skipping live test")


@skip_no_creds
class TestBedrockLive:
    """Live Bedrock integration tests — hit real AWS endpoints."""

    @pytest.mark.asyncio
    async def test_complete_returns_text(self):
        settings = get_settings()
        provider = get_provider("bedrock", settings)

        try:
            result = await provider.complete(
                system="You are a helpful assistant. Reply in one sentence.",
                user="What is the capital of France?",
            )
        except httpx.HTTPStatusError as exc:
            _skip_on_model_access_error(exc)
            raise

        assert isinstance(result, str)
        assert len(result) > 0
        assert "Paris" in result or "paris" in result.lower()
        print(f"\n[Bedrock complete] {result}")

    @pytest.mark.asyncio
    async def test_stream_yields_tokens(self):
        settings = get_settings()
        provider = get_provider("bedrock", settings)

        tokens: list[str] = []
        try:
            async for token in provider.stream(
                system="You are a helpful assistant. Reply in one sentence.",
                user="Name the largest planet in our solar system.",
            ):
                tokens.append(token)
        except httpx.HTTPStatusError as exc:
            _skip_on_model_access_error(exc)
            raise

        full = "".join(tokens)
        assert len(tokens) > 0
        assert "Jupiter" in full or "jupiter" in full.lower()
        print(f"\n[Bedrock stream] {full}")

    @pytest.mark.asyncio
    async def test_provider_name(self):
        settings = get_settings()
        provider = get_provider("bedrock", settings)
        assert provider.provider_name() == "bedrock"
