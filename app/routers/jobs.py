from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db import get_db
from app.jobs.job_runner import schedule_job
from app.models import JobStatus, MediaJob
from app.schemas import MediaJobDetail, MediaJobRead, MediaAnalysisRead, CaptionRead, RenderedVideoRead
from telegram import Bot

router = APIRouter(prefix="/jobs", tags=["jobs"])


@router.get("", response_model=list[MediaJobRead])
async def list_jobs(db: AsyncSession = Depends(get_db), limit: int = 50) -> list[MediaJob]:
    q = (
        select(MediaJob)
        .order_by(MediaJob.id.desc())
        .limit(min(limit, 200))
    )
    rows = (await db.execute(q)).scalars().all()
    return list(rows)


@router.get("/{job_id}", response_model=MediaJobDetail)
async def get_job(job_id: int, db: AsyncSession = Depends(get_db)) -> MediaJobDetail:
    q = await db.execute(
        select(MediaJob)
        .options(
            selectinload(MediaJob.analysis),
            selectinload(MediaJob.video),
            selectinload(MediaJob.captions),
        )
        .where(MediaJob.id == job_id)
    )
    job = q.scalar_one_or_none()
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    return MediaJobDetail(
        job=MediaJobRead.model_validate(job),
        analysis=MediaAnalysisRead.model_validate(job.analysis) if job.analysis else None,
        video=RenderedVideoRead.model_validate(job.video) if job.video else None,
        captions=[CaptionRead.model_validate(c) for c in job.captions],
    )


@router.get("/{job_id}/video")
async def get_job_video(job_id: int, db: AsyncSession = Depends(get_db)) -> FileResponse:
    q = await db.execute(
        select(MediaJob)
        .options(selectinload(MediaJob.video))
        .where(MediaJob.id == job_id)
    )
    job = q.scalar_one_or_none()
    if job is None or job.video is None:
        raise HTTPException(status_code=404, detail="Video not found")
    p = Path(job.video.mp4_path)
    if not p.is_file():
        raise HTTPException(status_code=404, detail="File missing on server")
    return FileResponse(p, media_type="video/mp4", filename=f"job-{job_id}.mp4")


@router.post("/{job_id}/regenerate")
async def regenerate_job(job_id: int, db: AsyncSession = Depends(get_db)) -> dict[str, str]:
    job = await db.get(MediaJob, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    job.status = JobStatus.pending
    await db.commit()
    # Bot token from settings — API-only regen needs bot; skip if no token
    from app import settings

    if not settings.TELEGRAM_BOT_TOKEN:
        raise HTTPException(status_code=503, detail="TELEGRAM_BOT_TOKEN not configured")
    bot = Bot(settings.TELEGRAM_BOT_TOKEN)
    schedule_job(job_id, bot)
    return {"status": "scheduled"}
