"""Pydantic Settings — single source of truth for all configuration.

Reads from environment variables / .env file.
"""
from __future__ import annotations

import enum
from pathlib import Path

from pydantic_settings import BaseSettings


class Provider(str, enum.Enum):
    ANTHROPIC = "anthropic"
    OPENAI = "openai"
    GROQ = "groq"
    BEDROCK = "bedrock"


class Settings(BaseSettings):
    # --- LLM provider keys ---
    anthropic_api_key: str = ""
    openai_api_key: str = ""
    groq_api_key: str = ""

    # --- AWS / Bedrock ---
    bedrock_api_key: str = ""
    aws_access_key_id: str = ""
    aws_secret_access_key: str = ""
    aws_region: str = "us-east-1"

    # --- Data source keys ---
    news_api_key: str = ""
    polygon_api_key: str = ""
    finnhub_api_key: str = ""

    # --- Web search & market data ---
    tavily_api_key: str = ""
    fmp_api_key: str = ""

    # --- Default provider ---
    default_provider: Provider = Provider.ANTHROPIC

    # --- Model names ---
    anthropic_model: str = "claude-sonnet-4-20250514"
    openai_model: str = "gpt-4o"
    groq_model: str = "llama-3.3-70b-versatile"
    bedrock_model: str = "amazon.nova-pro-v1:0"

    # --- Database ---
    database_url: str = "sqlite+aiosqlite:///./data/research.db"
    database_path: str = str(Path(__file__).resolve().parent.parent / "data" / "research.db")

    # --- Server ---
    backend_port: int = 8000
    frontend_url: str = "http://localhost:5173"

    # --- SEC EDGAR ---
    sec_user_agent: str = "equity-research-assistant research@example.com"

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8", "extra": "ignore"}


def get_settings() -> Settings:
    """Cached settings factory."""
    return Settings()
