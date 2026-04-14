"""Eval router — citation faithfulness scoring."""
from __future__ import annotations

import json
import logging

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from backend.config import Settings, get_settings
from backend.db.database import get_db
from backend.db.session_repo import SessionRepository
from backend.eval.faithfulness import score_faithfulness
from backend.providers import get_provider

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/eval", tags=["eval"])


class FaithfulnessRequest(BaseModel):
    session_id: str
    provider: str = "anthropic"


@router.post("/faithfulness")
async def eval_faithfulness(
    request: FaithfulnessRequest,
    settings: Settings = Depends(get_settings),
    db=Depends(get_db),
):
    """Score citation faithfulness for a memo."""
    repo = SessionRepository(db)
    session = await repo.get_session(request.session_id)

    if session is None:
        raise HTTPException(status_code=404, detail="Session not found")

    memo_data = json.loads(session["memo_json"]) if session.get("memo_json") else {}

    # Build memo text from sections
    memo_text = memo_data.get("summary", "")
    for section in memo_data.get("sections", []):
        memo_text += f"\n\n{section.get('heading', '')}\n{section.get('body', '')}"

    # Build source material from sources
    source_material = "\n".join(
        f"[{s.get('title', '')}] ({s.get('source_type', '')}): {s.get('url', '')}"
        for s in memo_data.get("sources", [])
    )

    provider = get_provider(request.provider, settings)
    result = await score_faithfulness(provider, memo_text, source_material)

    return result
