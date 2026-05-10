from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.models import BrandVoice
from app.schemas import BrandVoiceRead, BrandVoiceUpdate

router = APIRouter(prefix="/brand-voices", tags=["brand"])


@router.get("", response_model=list[BrandVoiceRead])
async def list_voices(db: AsyncSession = Depends(get_db)) -> list[BrandVoice]:
    q = select(BrandVoice).order_by(BrandVoice.id.asc())
    return list((await db.execute(q)).scalars().all())


@router.get("/{voice_id}", response_model=BrandVoiceRead)
async def get_voice(voice_id: int, db: AsyncSession = Depends(get_db)) -> BrandVoice:
    row = await db.get(BrandVoice, voice_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Not found")
    return row


@router.patch("/{voice_id}", response_model=BrandVoiceRead)
async def patch_voice(
    voice_id: int,
    payload: BrandVoiceUpdate,
    db: AsyncSession = Depends(get_db),
) -> BrandVoice:
    row = await db.get(BrandVoice, voice_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Not found")
    if payload.name is not None:
        row.name = payload.name
    if payload.tone is not None:
        row.tone = payload.tone
    if payload.example_captions is not None:
        row.example_captions = payload.example_captions
    if payload.active is not None:
        if payload.active:
            await db.execute(update(BrandVoice).values(active=False))
            row.active = True
        else:
            row.active = False
    await db.commit()
    await db.refresh(row)
    return row
