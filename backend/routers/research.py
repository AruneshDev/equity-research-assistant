"""Research pipeline router — POST /api/research + /api/research/stream."""
from __future__ import annotations

import json
import logging

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse

from backend.agents.orchestrator import Orchestrator
from backend.config import Settings, get_settings
from backend.models.schemas import ResearchRequest, ResearchResponse
from backend.providers import get_provider

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/research", tags=["research"])


@router.post("", response_model=ResearchResponse)
async def run_research(
    request: ResearchRequest,
    settings: Settings = Depends(get_settings),
) -> ResearchResponse:
    """Run the full pipeline and return the completed memo."""
    provider = get_provider(request.provider, settings)
    orchestrator = Orchestrator(provider)
    memo, elapsed = await orchestrator.run(request.ticker, request.provider)
    return ResearchResponse(memo=memo, elapsed_seconds=elapsed)


@router.post("/stream")
async def stream_research(
    request: ResearchRequest,
    settings: Settings = Depends(get_settings),
) -> StreamingResponse:
    """Run the pipeline, streaming AgentEvents over SSE."""
    provider = get_provider(request.provider, settings)
    orchestrator = Orchestrator(provider)

    async def event_generator():
        async for event in orchestrator.run_stream(request.ticker, request.provider):
            payload = event.model_dump(mode="json")
            yield f"data: {json.dumps(payload)}\n\n"
        yield "data: [DONE]\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
