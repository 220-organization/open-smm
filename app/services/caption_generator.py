from __future__ import annotations

from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Caption, CaptionPlatform, MediaAnalysis
from app.services import agent_prompts, ai_client
from app.services.media_analyzer import analysis_to_summary, parse_caption_body


async def generate_and_store_captions(
    session: AsyncSession,
    *,
    job_id: int,
    analysis: MediaAnalysis,
    brand_voice_id: int,
) -> tuple[Caption | None, Caption | None, dict[str, Any]]:
    summary = analysis_to_summary(analysis)
    meta: dict[str, Any] = {}

    raw_tt, m_tt = await ai_client.generate_caption_text(
        session,
        platform=CaptionPlatform.tiktok,
        analysis_summary=summary,
        brand_voice_id=brand_voice_id,
        instruction=agent_prompts.CAPTION_TIKTOK_INSTRUCTION,
    )
    meta["tiktok"] = m_tt
    cap_tt: Caption | None = None
    if raw_tt:
        body, tags, sound = parse_caption_body(raw_tt, CaptionPlatform.tiktok)
        cap_tt = Caption(
            job_id=job_id,
            platform=CaptionPlatform.tiktok,
            body=body,
            hashtags=tags,
            suggested_sound=sound,
            lang="en",
        )
        session.add(cap_tt)

    raw_ig, m_ig = await ai_client.generate_caption_text(
        session,
        platform=CaptionPlatform.instagram,
        analysis_summary=summary,
        brand_voice_id=brand_voice_id,
        instruction=agent_prompts.CAPTION_INSTAGRAM_INSTRUCTION,
    )
    meta["instagram"] = m_ig
    cap_ig: Caption | None = None
    if raw_ig:
        body, tags, sound = parse_caption_body(raw_ig, CaptionPlatform.instagram)
        cap_ig = Caption(
            job_id=job_id,
            platform=CaptionPlatform.instagram,
            body=body,
            hashtags=tags,
            suggested_sound=sound,
            lang="en",
        )
        session.add(cap_ig)

    await session.commit()
    if cap_tt:
        await session.refresh(cap_tt)
    if cap_ig:
        await session.refresh(cap_ig)
    return cap_tt, cap_ig, meta
