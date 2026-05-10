from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app import settings
from app.db import async_session_factory
from app.jobs import metrics_poller
from app.rate_limit_middleware import InMemoryIpRateLimiter, PerIpRateLimitMiddleware
from app.routers import approvals, brand, health, jobs, posts
from app.services import ai_client
from app.telegram_bot import build_application, start_telegram, stop_telegram
from app.telegram_notifier import notify_owner

logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parent.parent
UI_BUILD = BASE_DIR / "ui" / "build"
UI_STATIC = UI_BUILD / "static"
REACT_INDEX = UI_BUILD / "index.html"


@asynccontextmanager
async def lifespan(app: FastAPI):
    tg_app = None
    stop_metrics: Optional[asyncio.Event] = None
    metrics_task: Optional[asyncio.Task[None]] = None

    if settings.TELEGRAM_BOT_TOKEN and settings.TELEGRAM_SOURCE_CHAT_ID and settings.TELEGRAM_OWNER_CHAT_ID:
        tg_app = build_application()
        await start_telegram(tg_app)
        logger.info("Telegram bot polling started")
    else:
        logger.warning(
            "Telegram not fully configured — set TELEGRAM_BOT_TOKEN, TELEGRAM_SOURCE_CHAT_ID, TELEGRAM_OWNER_CHAT_ID"
        )

    try:
        async with async_session_factory() as session:
            try:
                startup_text = await ai_client.send_startup_info(session)
                await notify_owner(startup_text)
            except Exception as e:  # noqa: BLE001
                logger.warning("AI startup info failed: %s", e)
    except Exception as e:  # noqa: BLE001
        logger.warning("Database unavailable at startup (AI info skipped): %s", e)

    stop_metrics = asyncio.Event()
    metrics_task = asyncio.create_task(metrics_poller.metrics_poll_loop(stop_metrics))

    yield

    if metrics_task is not None and stop_metrics is not None:
        stop_metrics.set()
        metrics_task.cancel()
        try:
            await metrics_task
        except asyncio.CancelledError:
            pass

    if tg_app is not None:
        await stop_telegram(tg_app)
        logger.info("Telegram bot stopped")


app = FastAPI(title="Open SMM", description="Short-form social media manager", lifespan=lifespan)

_ip_rate_limiter = InMemoryIpRateLimiter(
    max_hits=settings.RATE_LIMIT_PER_IP_PER_MINUTE,
    window_sec=60.0,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(
    PerIpRateLimitMiddleware,
    limiter=_ip_rate_limiter,
    enabled=settings.RATE_LIMIT_ENABLED,
)

api = FastAPI()
api.include_router(health.router)
api.include_router(jobs.router)
api.include_router(approvals.router)
api.include_router(posts.router)
api.include_router(brand.router)

app.mount("/api", api)


@app.get("/health")
async def root_health() -> dict[str, str]:
    return {"status": "ok"}


if settings.OPEN_SMM_SERVE_SPA:
    _SPA_HEADERS = {"Cache-Control": "no-cache, no-store, must-revalidate"}
    if UI_STATIC.is_dir():
        app.mount("/static", StaticFiles(directory=str(UI_STATIC)), name="ui_static")

    def _spa_index() -> FileResponse:
        if not REACT_INDEX.is_file():
            raise HTTPException(status_code=503, detail="UI not built. Run: cd ui && npm run build")
        return FileResponse(REACT_INDEX, headers=_SPA_HEADERS)

    @app.get("/")
    async def root() -> FileResponse:
        return _spa_index()

    @app.get("/inbox")
    async def inbox_page() -> FileResponse:
        return _spa_index()

    @app.get("/jobs/{job_id}")
    async def job_detail_page(job_id: int) -> FileResponse:  # noqa: ARG001
        return _spa_index()

    @app.get("/posts")
    async def posts_page() -> FileResponse:
        return _spa_index()

    @app.get("/brand")
    async def brand_page() -> FileResponse:
        return _spa_index()
else:

    @app.get("/")
    async def root_json() -> dict[str, str]:
        return {"service": "Open SMM API", "docs": "/docs", "health": "/health", "api": "/api"}
