"""Provider factory — the ONLY place concrete providers are instantiated."""
from __future__ import annotations

from backend.config import Provider, Settings
from backend.providers.base import LLMProvider
from backend.providers.anthropic import AnthropicProvider
from backend.providers.openai import OpenAIProvider


def get_provider(provider: str | Provider, settings: Settings) -> LLMProvider:
    """Return the correct LLMProvider for the given provider name.

    This is the single instantiation point — agents never import SDK modules.
    """
    if isinstance(provider, str):
        provider = Provider(provider)

    if provider == Provider.ANTHROPIC:
        return AnthropicProvider(
            api_key=settings.anthropic_api_key,
            model=settings.anthropic_model,
        )
    elif provider == Provider.OPENAI:
        return OpenAIProvider(
            api_key=settings.openai_api_key,
            model=settings.openai_model,
            name="openai",
        )
    elif provider == Provider.GROQ:
        return OpenAIProvider(
            api_key=settings.groq_api_key,
            model=settings.groq_model,
            base_url="https://api.groq.com/openai/v1",
            name="groq",
        )
    elif provider == Provider.BEDROCK:
        from backend.providers.bedrock import BedrockProvider

        return BedrockProvider(
            model=settings.bedrock_model,
            bedrock_api_key=settings.bedrock_api_key,
            aws_access_key_id=settings.aws_access_key_id,
            aws_secret_access_key=settings.aws_secret_access_key,
            aws_region=settings.aws_region,
        )
    else:
        raise ValueError(f"Unknown provider: {provider}")
