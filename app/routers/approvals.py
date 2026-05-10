from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.jobs.job_runner import publish_approved_job
from app.models import AiFewShot, Approval, ApprovalDecision, Caption, MediaJob
from app.services.brand_voice import get_active_brand_voice_id
from telegram import Bot

router = APIRouter(prefix="/approvals", tags=["approvals"])


@router.post("/{job_id}/approve")
async def approve_job(job_id: int, db: AsyncSession = Depends(get_db)) -> dict[str, str]:
    appr = await db.get(Approval, job_id)
    job = await db.get(MediaJob, job_id)
    if not appr or not job:
        raise HTTPException(status_code=404, detail="Job or approval not found")
    appr.decision = ApprovalDecision.approved
    appr.decided_at = datetime.now(timezone.utc)
    brand_id = await get_active_brand_voice_id(db)
    res = await db.execute(select(Caption).where(Caption.job_id == job_id))
    for c in res.scalars().all():
        db.add(
            AiFewShot(
                brand_voice_id=brand_id,
                platform=c.platform,
                media_subject=job.raw_dir or "",
                original_caption=c.body,
                approved_caption=c.body,
            )
        )
    await db.commit()
    from app import settings

    if not settings.TELEGRAM_BOT_TOKEN:
        raise HTTPException(status_code=503, detail="TELEGRAM_BOT_TOKEN not configured")
    await publish_approved_job(job_id, Bot(settings.TELEGRAM_BOT_TOKEN))
    return {"status": "posted"}


@router.post("/{job_id}/reject")
async def reject_job(job_id: int, db: AsyncSession = Depends(get_db)) -> dict[str, str]:
    appr = await db.get(Approval, job_id)
    job = await db.get(MediaJob, job_id)
    if appr:
        appr.decision = ApprovalDecision.rejected
        appr.decided_at = datetime.now(timezone.utc)
    if job:
        from app.models import JobStatus

        job.status = JobStatus.rejected
    await db.commit()
    return {"status": "rejected"}
