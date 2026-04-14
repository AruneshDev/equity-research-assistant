"""aiosqlite database setup — init_db() and get_db() dependency."""
from __future__ import annotations

import logging
import os
from collections.abc import AsyncGenerator

import aiosqlite

from backend.config import get_settings

logger = logging.getLogger(__name__)

_DB_PATH: str = get_settings().database_path


async def init_db() -> None:
    """Create tables if they don't exist. Called once at application startup."""
    # Ensure the data/ directory exists
    os.makedirs(os.path.dirname(_DB_PATH), exist_ok=True)

    async with aiosqlite.connect(_DB_PATH) as db:
        await db.execute(
            """
            CREATE TABLE IF NOT EXISTS sessions (
                id           TEXT PRIMARY KEY,
                ticker       TEXT NOT NULL,
                memo_json    TEXT NOT NULL,
                provider     TEXT NOT NULL,
                model        TEXT NOT NULL DEFAULT '',
                created_at   TEXT NOT NULL DEFAULT (datetime('now')),
                updated_at   TEXT NOT NULL DEFAULT (datetime('now'))
            )
            """
        )
        await db.execute(
            """
            CREATE TABLE IF NOT EXISTS messages (
                id           INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id   TEXT NOT NULL REFERENCES sessions(id),
                role         TEXT NOT NULL,
                content      TEXT NOT NULL,
                created_at   TEXT NOT NULL DEFAULT (datetime('now'))
            )
            """
        )
        await db.execute(
            """
            CREATE TABLE IF NOT EXISTS feedback (
                id           INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id   TEXT NOT NULL,
                rating       TEXT NOT NULL,
                created_at   TEXT NOT NULL DEFAULT (datetime('now')),
                FOREIGN KEY (session_id) REFERENCES sessions(id)
            )
            """
        )
        await db.commit()
    logger.info("Database initialised at %s", _DB_PATH)


async def get_db() -> AsyncGenerator[aiosqlite.Connection, None]:
    """Yield a database connection — used as a FastAPI dependency."""
    db = await aiosqlite.connect(_DB_PATH)
    db.row_factory = aiosqlite.Row
    try:
        yield db  # type: ignore[misc]
    finally:
        await db.close()
