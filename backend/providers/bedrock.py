"""AWS Bedrock LLM provider — model-agnostic via Converse API.

Bearer-token mode uses the Bedrock Runtime REST API (httpx).
IAM mode uses boto3's bedrock-runtime client.

The Converse API is model-agnostic — the same request format works for
Anthropic Claude, Amazon Nova, Meta Llama, etc.
"""
from __future__ import annotations

import json
import logging
from typing import AsyncIterator

import httpx

from backend.providers.base import LLMProvider

logger = logging.getLogger(__name__)


def _ensure_inference_profile(model_id: str) -> str:
    """Return a cross-region inference profile ID.

    Bearer-token auth requires an inference-profile model identifier
    (e.g. ``us.anthropic.claude-…``) rather than a bare model ID.
    If the caller already supplied a profile-prefixed ID we return it
    unchanged.
    """
    if "." in model_id and model_id.split(".")[0] in (
        "us", "eu", "ap", "amazon", "meta", "cohere", "mistral",
    ):
        return model_id  # already a profile / namespaced ID
    return f"us.{model_id}"


class BedrockProvider(LLMProvider):
    """LLM provider for AWS Bedrock using the Converse API.

    Supports two authentication modes:

    1. **Bearer-token (BEDROCK_API_KEY)** — set ``BEDROCK_API_KEY`` in ``.env``.
       The raw key value (including the ``bedrock-api-key-…`` prefix) is sent
       as ``Authorization: Bearer <key>`` to the Bedrock Runtime REST API.
       The model ID is automatically promoted to a cross-region inference
       profile (e.g. ``us.amazon.nova-pro-v1:0``) because the bearer-token
       endpoint requires it.
    2. **IAM credentials** — set ``AWS_ACCESS_KEY_ID`` + ``AWS_SECRET_ACCESS_KEY``.
       Uses ``boto3`` bedrock-runtime client (sync calls off-loaded to executor).

    Uses the Converse / ConverseStream APIs for model-agnostic inference.
    """

    def __init__(
        self,
        model: str = "amazon.nova-pro-v1:0",
        bedrock_api_key: str = "",
        aws_access_key_id: str = "",
        aws_secret_access_key: str = "",
        aws_region: str = "us-east-1",
    ) -> None:
        self._region = aws_region
        self._api_key = bedrock_api_key.strip()

        if self._api_key:
            # Bearer-token mode — use httpx against Bedrock Runtime REST API.
            # The model MUST be a cross-region inference profile ID.
            self._mode = "presigned"
            self._model = _ensure_inference_profile(model)
            self._base_url = (
                f"https://bedrock-runtime.{aws_region}.amazonaws.com"
            )
            logger.info(
                "BedrockProvider using bearer-token auth (region=%s, model=%s)",
                aws_region, self._model,
            )
        elif aws_access_key_id and aws_secret_access_key:
            # Standard IAM mode via boto3
            import boto3

            self._mode = "iam"
            self._model = model
            kwargs: dict = {"region_name": aws_region}
            kwargs["aws_access_key_id"] = aws_access_key_id
            kwargs["aws_secret_access_key"] = aws_secret_access_key
            self._client = boto3.client("bedrock-runtime", **kwargs)
            logger.info("BedrockProvider using IAM auth (region=%s)", aws_region)
        else:
            # Fallback — boto3 with default credential chain (env / instance role)
            import boto3

            self._mode = "iam"
            self._model = model
            self._client = boto3.client("bedrock-runtime", region_name=aws_region)
            logger.info("BedrockProvider using default credential chain (region=%s)", aws_region)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def complete(self, system: str, user: str) -> str:
        if self._mode == "presigned":
            return await self._complete_presigned(system, user)
        return await self._complete_iam(system, user)

    async def stream(self, system: str, user: str) -> AsyncIterator[str]:
        if self._mode == "presigned":
            async for token in self._stream_presigned(system, user):
                yield token
        else:
            async for token in self._stream_iam(system, user):
                yield token

    def provider_name(self) -> str:
        return "bedrock"

    # ------------------------------------------------------------------
    # Converse API request builders
    # ------------------------------------------------------------------

    def _converse_body(self, system: str, user: str) -> str:
        """Build a Converse API request body (model-agnostic)."""
        body: dict = {
            "messages": [
                {"role": "user", "content": [{"text": user}]},
            ],
            "inferenceConfig": {"maxTokens": 4096},
        }
        if system:
            body["system"] = [{"text": system}]
        return json.dumps(body)

    def _converse_url(self) -> str:
        return f"{self._base_url}/model/{self._model}/converse"

    def _converse_stream_url(self) -> str:
        return f"{self._base_url}/model/{self._model}/converse-stream"

    def _bearer_headers(self) -> dict[str, str]:
        """Build auth headers for bearer-token mode."""
        return {
            "Content-Type": "application/json",
            "Accept": "application/json",
            "Authorization": f"Bearer {self._api_key}",
        }

    # ------------------------------------------------------------------
    # Bearer-token mode  (httpx + Converse API)
    # ------------------------------------------------------------------

    async def _complete_presigned(self, system: str, user: str) -> str:
        body = self._converse_body(system, user)
        url = self._converse_url()

        async with httpx.AsyncClient(timeout=60) as client:
            resp = await client.post(
                url,
                content=body,
                headers=self._bearer_headers(),
            )
            resp.raise_for_status()
            result = resp.json()

        # Converse response: {"output":{"message":{"content":[{"text":"..."}]}}}
        return result["output"]["message"]["content"][0]["text"]

    async def _stream_presigned(self, system: str, user: str) -> AsyncIterator[str]:
        body = self._converse_body(system, user)
        url = self._converse_stream_url()

        headers = self._bearer_headers()
        headers["Accept"] = "application/vnd.amazon.eventstream"

        async with httpx.AsyncClient(timeout=120) as client:
            async with client.stream("POST", url, content=body, headers=headers) as resp:
                if resp.status_code >= 400:
                    # Must read body before raising so callers can inspect .text
                    await resp.aread()
                    resp.raise_for_status()
                async for parsed in self._parse_event_stream(resp):
                    yield parsed

    async def _parse_event_stream(self, resp: httpx.Response) -> AsyncIterator[str]:
        """Parse Bedrock's binary event-stream into text deltas.

        The Bedrock Runtime ``converse-stream`` endpoint returns
        `Amazon Event Stream`_ binary-framed messages.  Each frame contains
        a JSON payload with Converse-format events.

        Converse stream frame types (we care about):
        - ``{"delta": {"text": "..."}, "contentBlockIndex": N}`` — text delta
        - ``{"stopReason": "end_turn"}`` — generation complete

        InvokeModel stream frame types (legacy, also handled):
        - ``{"bytes": "<b64>"}`` wrapping ``{"type":"content_block_delta","delta":{"text":"..."}}``
        """
        buf = b""
        async for chunk in resp.aiter_bytes():
            buf += chunk
            # Each event-stream frame starts with a big-endian 4-byte total
            # length.  We try to pull complete frames out of the buffer.
            while len(buf) >= 4:
                total_len = int.from_bytes(buf[:4], "big")
                if len(buf) < total_len:
                    break  # wait for more bytes
                # Skip: 4 (total_len) + 4 (headers_len) + 4 (prelude crc) + headers
                headers_len = int.from_bytes(buf[4:8], "big")
                payload_offset = 4 + 4 + 4 + headers_len  # prelude(12) + headers
                payload_end = total_len - 4  # exclude message CRC
                payload = buf[payload_offset:payload_end]
                buf = buf[total_len:]

                if not payload:
                    continue
                try:
                    data = json.loads(payload)
                except json.JSONDecodeError:
                    continue

                # --- Converse stream format ---
                # Text deltas: {"contentBlockIndex":0,"delta":{"text":"..."}}
                delta = data.get("delta")
                if isinstance(delta, dict):
                    text = delta.get("text", "")
                    if text:
                        yield text
                    continue

                # --- InvokeModel stream format (legacy/fallback) ---
                # Frames: {"bytes":"<b64>"} wrapping Anthropic JSON
                import base64 as _b64

                b64 = data.get("bytes", "")
                if b64:
                    try:
                        inner = json.loads(_b64.b64decode(b64))
                    except Exception:
                        continue
                    if inner.get("type") == "content_block_delta":
                        text = inner.get("delta", {}).get("text", "")
                        if text:
                            yield text

    # ------------------------------------------------------------------
    # IAM mode  (boto3 + Converse API)
    # ------------------------------------------------------------------

    async def _complete_iam(self, system: str, user: str) -> str:
        import asyncio

        loop = asyncio.get_running_loop()

        kwargs: dict = {
            "modelId": self._model,
            "messages": [
                {"role": "user", "content": [{"text": user}]},
            ],
            "inferenceConfig": {"maxTokens": 4096},
        }
        if system:
            kwargs["system"] = [{"text": system}]

        response = await loop.run_in_executor(
            None,
            lambda: self._client.converse(**kwargs),
        )

        return response["output"]["message"]["content"][0]["text"]

    async def _stream_iam(self, system: str, user: str) -> AsyncIterator[str]:
        import asyncio

        loop = asyncio.get_running_loop()

        kwargs: dict = {
            "modelId": self._model,
            "messages": [
                {"role": "user", "content": [{"text": user}]},
            ],
            "inferenceConfig": {"maxTokens": 4096},
        }
        if system:
            kwargs["system"] = [{"text": system}]

        response = await loop.run_in_executor(
            None,
            lambda: self._client.converse_stream(**kwargs),
        )

        event_stream = response.get("stream")
        if event_stream is None:
            return

        for event in event_stream:
            delta = event.get("contentBlockDelta", {}).get("delta", {})
            text = delta.get("text", "")
            if text:
                yield text
