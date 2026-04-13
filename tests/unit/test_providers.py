"""Provider contract tests — verify all providers implement the LLMProvider ABC.

No real API calls are made. These tests verify construction and interface compliance.
"""
from __future__ import annotations

import pytest

from backend.providers.base import LLMProvider
from backend.providers.anthropic import AnthropicProvider
from backend.providers.openai import OpenAIProvider
from backend.providers.bedrock import BedrockProvider, _ensure_inference_profile
from backend.providers import get_provider
from backend.config import Provider, Settings
from tests.mock_provider import MockProvider


# ---------------------------------------------------------------------------
# ABC compliance — every provider must implement all abstract methods
# ---------------------------------------------------------------------------

class TestProviderABC:
    """Ensure each provider subclass is a valid LLMProvider."""

    def test_mock_is_llm_provider(self):
        assert isinstance(MockProvider(), LLMProvider)

    def test_anthropic_is_llm_provider(self):
        p = AnthropicProvider(api_key="test-key", model="claude-test")
        assert isinstance(p, LLMProvider)
        assert p.provider_name() == "anthropic"

    def test_openai_is_llm_provider(self):
        p = OpenAIProvider(api_key="test-key", model="gpt-test", name="openai")
        assert isinstance(p, LLMProvider)
        assert p.provider_name() == "openai"

    def test_openai_groq_variant(self):
        p = OpenAIProvider(
            api_key="test-key",
            model="llama-test",
            base_url="https://api.groq.com/openai/v1",
            name="groq",
        )
        assert isinstance(p, LLMProvider)
        assert p.provider_name() == "groq"

    def test_bedrock_is_llm_provider_presigned(self):
        # Bearer-token mode — no boto3 needed
        p = BedrockProvider(
            model="anthropic.claude-test",
            bedrock_api_key="bedrock-api-key-dGVzdA==",
            aws_region="us-east-1",
        )
        assert isinstance(p, LLMProvider)
        assert p.provider_name() == "bedrock"

    def test_bedrock_presigned_promotes_model_to_inference_profile(self):
        p = BedrockProvider(
            model="anthropic.claude-test",
            bedrock_api_key="my-key",
            aws_region="us-east-1",
        )
        # Model should be promoted to us.anthropic.claude-test
        assert p._model == "us.anthropic.claude-test"

    def test_bedrock_presigned_keeps_existing_profile(self):
        p = BedrockProvider(
            model="us.anthropic.claude-test",
            bedrock_api_key="my-key",
            aws_region="us-east-1",
        )
        # Already prefixed — should stay unchanged
        assert p._model == "us.anthropic.claude-test"

    def test_ensure_inference_profile(self):
        assert _ensure_inference_profile("anthropic.claude-3") == "us.anthropic.claude-3"
        assert _ensure_inference_profile("us.anthropic.claude-3") == "us.anthropic.claude-3"
        assert _ensure_inference_profile("eu.anthropic.claude-3") == "eu.anthropic.claude-3"
        assert _ensure_inference_profile("amazon.titan-v2") == "amazon.titan-v2"

    def test_bedrock_is_llm_provider_iam(self):
        # IAM mode — boto3 client created
        p = BedrockProvider(
            model="anthropic.claude-test",
            aws_access_key_id="AKIAIOSFODNN7EXAMPLE",
            aws_secret_access_key="wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY",
            aws_region="us-east-1",
        )
        assert isinstance(p, LLMProvider)
        assert p.provider_name() == "bedrock"


# ---------------------------------------------------------------------------
# Provider factory
# ---------------------------------------------------------------------------

class TestProviderFactory:
    """Test the get_provider() factory for every supported provider."""

    def _settings(self, **overrides) -> Settings:
        defaults = {
            "anthropic_api_key": "sk-ant-test",
            "openai_api_key": "sk-test",
            "groq_api_key": "gsk-test",
            "bedrock_api_key": "bedrock-api-key-dGVzdA==",
            "aws_access_key_id": "",
            "aws_secret_access_key": "",
            "aws_region": "us-east-1",
        }
        defaults.update(overrides)
        return Settings(**defaults)

    def test_factory_anthropic(self):
        p = get_provider("anthropic", self._settings())
        assert isinstance(p, AnthropicProvider)
        assert p.provider_name() == "anthropic"

    def test_factory_openai(self):
        p = get_provider("openai", self._settings())
        assert isinstance(p, OpenAIProvider)
        assert p.provider_name() == "openai"

    def test_factory_groq(self):
        p = get_provider("groq", self._settings())
        assert isinstance(p, OpenAIProvider)
        assert p.provider_name() == "groq"

    def test_factory_bedrock(self):
        p = get_provider("bedrock", self._settings())
        assert isinstance(p, BedrockProvider)
        assert p.provider_name() == "bedrock"

    def test_factory_enum_input(self):
        p = get_provider(Provider.ANTHROPIC, self._settings())
        assert isinstance(p, AnthropicProvider)

    def test_factory_unknown_raises(self):
        with pytest.raises(ValueError, match="not a valid Provider|Unknown provider"):
            get_provider("nonexistent", self._settings())


# ---------------------------------------------------------------------------
# Mock provider functional tests (ensure contract works end-to-end)
# ---------------------------------------------------------------------------

class TestMockProviderContract:
    """Extra mock provider tests for edge cases."""

    @pytest.mark.asyncio
    async def test_complete_with_empty_string(self):
        p = MockProvider(response_text="")
        result = await p.complete(system="sys", user="usr")
        assert result == ""

    @pytest.mark.asyncio
    async def test_stream_custom_chunks(self):
        chunks = ["Hello", " ", "World"]
        p = MockProvider(response_text="ignored", stream_chunks=chunks)
        tokens = [t async for t in p.stream(system="sys", user="usr")]
        assert tokens == chunks

    @pytest.mark.asyncio
    async def test_stream_records_calls(self):
        p = MockProvider()
        _ = [t async for t in p.stream(system="s1", user="u1")]
        assert len(p.stream_calls) == 1
        assert p.stream_calls[0] == ("s1", "u1")
