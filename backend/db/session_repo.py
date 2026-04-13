"""SessionRepository — ALL SQL lives here and nowhere else."""
from __future__ import annotations

import logging
import uuid
from datetime import UTC, datetime

import aiosqlite

from backend.models.chat_schemas import ChatMessage, Role

logger = logging.getLogger(__name__)


class SessionRepository:
    """Encapsulates every database query for chat sessions and messages."""

    def __init__(self, db: aiosqlite.Connection) -> None:
        self._db = db

    # ------------------------------------------------------------------
    # Sessions
    # ------------------------------------------------------------------

    async def create_session(
        self, ticker: str, memo_json: str, provider: str, model: str = ""
    ) -> str:
        """Create a new chat session and return its ID."""
        session_id = str(uuid.uuid4())
        now = datetime.now(UTC).isoformat()
        await self._db.execute(
            """
            INSERT INTO sessions (id, ticker, memo_json, provider, model, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (session_id, ticker.upper(), memo_json, provider, model, now, now),
        )
        await self._db.commit()
        logger.info("Created session %s for %s", session_id, ticker)
        return session_id

    async def get_session(self, session_id: str) -> dict | None:
        """Return session row as dict, or None."""
        cursor = await self._db.execute(
            "SELECT id, ticker, memo_json, provider, model, created_at, updated_at FROM sessions WHERE id = ?",
            (session_id,),
        )
        row = await cursor.fetchone()
        if row is None:
            return None
        return {
            "id": row[0],
            "ticker": row[1],
            "memo_json": row[2],
            "provider": row[3],
            "model": row[4],
            "created_at": row[5],
            "updated_at": row[6],
        }

    # ------------------------------------------------------------------
    # Messages
    # ------------------------------------------------------------------

    async def add_message(
        self, session_id: str, role: Role, content: str
    ) -> None:
        """Persist a single message and bump session updated_at."""
        now = datetime.now(UTC).isoformat()
        await self._db.execute(
            """
            INSERT INTO messages (session_id, role, content, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (session_id, role.value, content, now),
        )
        await self._db.execute(
            "UPDATE sessions SET updated_at = ? WHERE id = ?",
            (now, session_id),
        )
        await self._db.commit()

    async def get_messages(self, session_id: str) -> list[ChatMessage]:
        """Return all messages for a session, ordered chronologically."""
        cursor = await self._db.execute(
            """
            SELECT role, content, created_at
            FROM messages
            WHERE session_id = ?
            ORDER BY id ASC
            """,
            (session_id,),
        )
        rows = await cursor.fetchall()
        return [
            ChatMessage(
                role=Role(row[0]),
                content=row[1],
                timestamp=datetime.fromisoformat(row[2]),
            )
            for row in rows
        ]
