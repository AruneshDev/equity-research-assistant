"""FastAPI app with lifespan for DB init."""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.config import get_settings
from backend.db.database import init_db
from backend.routers import health, research, chat, history, eval_router, feedback

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)-8s %(name)s — %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup: initialise the database. Shutdown: nothing to clean up."""
    await init_db()
    logger.info("Database initialised — app ready")
    yield


settings = get_settings()

app = FastAPI(
    title="Equity Research Assistant",
    description="Multi-agent investment research pipeline",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_url, "http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router)
app.include_router(research.router)
app.include_router(chat.router)
app.include_router(history.router)
app.include_router(eval_router.router)
app.include_router(feedback.router)
