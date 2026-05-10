from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.models import CaptionPlatform, MediaAnalysis, MediaJob
from app.services import ai_client
from app.services.brand_voice import get_brand_voice_row


async def analyze_job_media(
    session: AsyncSession,
    job: MediaJob,
    image_path: Path,
    *,
    brand_voice_id: int,
) -> tuple[Optional[MediaAnalysis], dict[str, Any]]:
    bv = await get_brand_voice_row(session, brand_voice_id)
    tone = bv.tone if bv else ""
    examples = list(bv.example_captions or []) if bv else []

    data, meta = await ai_client.analyze_media_image(
        session,
        image_path,
        brand_tone=tone,
        example_captions=examples,
    )
    if not data:
        return None, meta

    analysis = MediaAnalysis(
        job_id=job.id,
        subject=data.get("subject"),
        mood=data.get("mood"),
        theme=data.get("theme"),
        story=data.get("story"),
        hook_idea=data.get("hook_idea"),
        quality_ok=bool(data.get("quality_ok", True)),
        raw_json=data,
    )
    session.add(analysis)
    await session.commit()
    await session.refresh(analysis)
    return analysis, meta


def analysis_to_summary(analysis: MediaAnalysis) -> str:
    return json.dumps(
        {
            "subject": analysis.subject,
            "mood": analysis.mood,
            "theme": analysis.theme,
            "story": analysis.story,
            "hook_idea": analysis.hook_idea,
        },
        ensure_ascii=False,
    )


def parse_caption_body(raw: str, platform: CaptionPlatform) -> tuple[str, list[str], Optional[str]]:
    """Split hashtags line and SOUND: line from model output."""
    lines = [ln.rstrip() for ln in raw.strip().splitlines()]
    sound: Optional[str] = None
    body_lines: list[str] = []
    hashtags: list[str] = []
    for ln in lines:
        if ln.upper().startswith("SOUND:"):
            sound = ln.split(":", 1)[-1].strip()
            continue
        if platform == CaptionPlatform.tiktok and "#" in ln and all(
            w.startswith("#") or not w for w in ln.split()
        ):
            hashtags.extend([w for w in ln.split() if w.startswith("#")])
            continue
        body_lines.append(ln)
    text = "\n".join(body_lines).strip()
    if platform == CaptionPlatform.instagram:
        # collect trailing hashtags from last lines
        while body_lines and "#" in body_lines[-1]:
            tail = body_lines.pop()
            hashtags.extend([w for w in tail.split() if w.startswith("#")])
        text = "\n".join(body_lines).strip()
    return text, hashtags, sound
