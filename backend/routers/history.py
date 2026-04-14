"""History router — list and load past research memos."""
from __future__ import annotations

import json
import logging

from fastapi import APIRouter, Depends, HTTPException

from backend.db.database import get_db
from backend.db.session_repo import SessionRepository

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/history", tags=["history"])


@router.get("")
async def list_memos(db=Depends(get_db)):
    """List recent research memos."""
    repo = SessionRepository(db)
    sessions = await repo.list_sessions(limit=20)

    items = []
    for s in sessions:
        memo_data = {}
        try:
            memo_data = json.loads(s["memo_json"]) if s.get("memo_json") else {}
        except (json.JSONDecodeError, TypeError):
            pass

        items.append({
            "session_id": s["id"],
            "ticker": s["ticker"],
            "company_name": memo_data.get("company_name", s["ticker"]),
            "overall_confidence": memo_data.get("overall_confidence", "medium"),
            "created_at": s["created_at"],
        })

    return items


@router.get("/{session_id}")
async def get_memo(session_id: str, db=Depends(get_db)):
    """Load a specific memo by session ID."""
    repo = SessionRepository(db)
    session = await repo.get_session(session_id)

    if session is None:
        raise HTTPException(status_code=404, detail="Session not found")

    memo_data = {}
    try:
        memo_data = json.loads(session["memo_json"]) if session.get("memo_json") else {}
    except (json.JSONDecodeError, TypeError):
        pass

    return {"session_id": session_id, "memo": memo_data}


@router.delete("")
async def clear_history(db=Depends(get_db)):
    """Delete all research memo history."""
    repo = SessionRepository(db)
    count = await repo.clear_all_sessions()
    return {"status": "ok", "deleted": count}
