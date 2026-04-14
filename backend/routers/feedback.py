"""Feedback router — thumbs up/down on memos."""
from __future__ import annotations

import logging

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from backend.db.database import get_db
from backend.db.session_repo import SessionRepository

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/feedback", tags=["feedback"])


class FeedbackRequest(BaseModel):
    session_id: str
    rating: str  # "useful" | "not_useful"


@router.post("")
async def submit_feedback(request: FeedbackRequest, db=Depends(get_db)):
    """Save feedback for a memo."""
    repo = SessionRepository(db)
    await repo.add_feedback(request.session_id, request.rating)
    return {"status": "ok"}


@router.get("/{session_id}")
async def get_feedback(session_id: str, db=Depends(get_db)):
    """Get feedback for a session."""
    repo = SessionRepository(db)
    feedback = await repo.get_feedback(session_id)
    return feedback
