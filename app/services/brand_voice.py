from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import BrandVoice


async def get_active_brand_voice_id(session: AsyncSession) -> int:
    q = select(BrandVoice).where(BrandVoice.active.is_(True)).limit(1)
    row = (await session.execute(q)).scalar_one_or_none()
    if row is None:
        q2 = select(BrandVoice).order_by(BrandVoice.id.asc()).limit(1)
        row = (await session.execute(q2)).scalar_one_or_none()
    if row is None:
        return 1
    return int(row.id)


async def get_brand_voice_row(session: AsyncSession, brand_voice_id: int) -> BrandVoice | None:
    return await session.get(BrandVoice, brand_voice_id)
