"""
Anthropic Claude via OpenAI-compatible /v1/chat/completions (same pattern as admin-bot).
"""
from __future__ import annotations

import base64
import json
import logging
import re
import time
from pathlib import Path
from typing import Any, Optional

import httpx
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app import settings
from app.models import AiFewShot, AiUsage, BrandVoice, CaptionPlatform
from app.services import agent_prompts
from app.telegram_notifier import notify_owner

logger = logging.getLogger(__name__)

ANTHROPIC_API_URL = settings.ANTHROPIC_API_URL
BILLING_ALERT_COOLDOWN_SEC = 30 * 60
MAX_BILLING_ERROR_SNIPPET_LENGTH = 800

COST_PER_1M_INPUT = 3.0
COST_PER_1M_OUTPUT = 15.0

_last_billing_alert_at = 0.0

EST_SYSTEM_TOKENS = 400
EST_PAIR_TOKENS = 100
EST_USER_MSG_TOKENS = 50


def is_anthropic_billing_error(status: int, response_text: str) -> bool:
    if not response_text:
        return False
    if status not in (400, 402, 429):
        return False
    return bool(
        re.search(
            r"credit balance is too low|plans\s*&\s*billing|upgrade or purchase credits|insufficient credits",
            response_text,
            re.I,
        )
    )


async def _notify_billing_issue(response_text: str) -> None:
    global _last_billing_alert_at
    now = time.monotonic()
    if now - _last_billing_alert_at < BILLING_ALERT_COOLDOWN_SEC:
        return
    _last_billing_alert_at = now
    snippet = response_text[:MAX_BILLING_ERROR_SNIPPET_LENGTH]
    text = (
        "Anthropic billing issue detected in Open SMM AI client.\n"
        "AI features are temporarily unavailable until billing is restored.\n\n"
        f"API response: {snippet}"
    )
    await notify_owner(text)


async def record_usage(session: AsyncSession, input_tokens: int, output_tokens: int) -> None:
    cost = (input_tokens / 1e6) * COST_PER_1M_INPUT + (output_tokens / 1e6) * COST_PER_1M_OUTPUT
    session.add(AiUsage(input_tokens=input_tokens, output_tokens=output_tokens, cost_usd=cost))
    await session.commit()


async def anthropic_chat(
    session: AsyncSession,
    *,
    model: str,
    messages: list[dict[str, Any]],
    max_tokens: int,
    temperature: float = 0.5,
) -> tuple[Optional[str], dict[str, Any]]:
    """
    Returns (assistant_text_or_none, meta dict with raw status on error).
    """
    if not settings.is_ai_agent_enabled():
        return None, {"disabled": True}
    api_key = settings.ANTHROPIC_API_KEY
    if not api_key:
        return None, {"error": "no_api_key"}

    payload = {
        "model": model,
        "messages": messages,
        "max_tokens": max_tokens,
        "temperature": temperature,
    }
    async with httpx.AsyncClient(timeout=120.0) as client:
        resp = await client.post(
            ANTHROPIC_API_URL,
            headers={"Content-Type": "application/json", "x-api-key": api_key},
            json=payload,
        )
        text_body = resp.text
        if not resp.is_success:
            if is_anthropic_billing_error(resp.status_code, text_body):
                await _notify_billing_issue(text_body)
            return None, {"status": resp.status_code, "body": text_body[:2000]}

        data = resp.json()
        choice = (data.get("choices") or [{}])[0]
        msg = choice.get("message") or {}
        raw = (msg.get("content") or "").strip()
        usage = data.get("usage") or {}
        inp = usage.get("input_tokens")
        out = usage.get("output_tokens")
        if isinstance(inp, int) and isinstance(out, int):
            await record_usage(session, inp, out)
        return raw or None, {"usage": usage}


def _image_part(path: Path, mime: str = "image/jpeg") -> dict[str, Any]:
    b64 = base64.standard_b64encode(path.read_bytes()).decode("ascii")
    return {
        "type": "image_url",
        "image_url": {"url": f"data:{mime};base64,{b64}"},
    }


async def analyze_media_image(
    session: AsyncSession,
    image_path: Path,
    *,
    brand_tone: str,
    example_captions: list[str],
) -> tuple[Optional[dict[str, Any]], dict[str, Any]]:
    mime = "image/jpeg"
    if image_path.suffix.lower() in (".png",):
        mime = "image/png"
    user_text = (
        f"{agent_prompts.ANALYSIS_USER_INSTRUCTION}\n\n"
        f"Brand tone: {brand_tone}\n"
        f"Example captions: {json.dumps(example_captions[:8], ensure_ascii=False)}"
    )
    messages: list[dict[str, Any]] = [
        {"role": "system", "content": agent_prompts.SHORT_FORM_AGENT_SYSTEM_PROMPT},
        {
            "role": "user",
            "content": [
                {"type": "text", "text": user_text},
                _image_part(image_path, mime=mime),
            ],
        },
    ]
    img_bytes = image_path.stat().st_size if image_path.is_file() else 0
    logger.info(
        "Vision analyze_media_image: model=%s path=%s image_bytes=%s (image body not logged)",
        settings.ANTHROPIC_MODEL_VISION,
        image_path,
        img_bytes,
    )
    logger.info("Vision system prompt:\n%s", agent_prompts.SHORT_FORM_AGENT_SYSTEM_PROMPT)
    logger.info("Vision user text (no image):\n%s", user_text)

    raw, meta = await anthropic_chat(
        session,
        model=settings.ANTHROPIC_MODEL_VISION,
        messages=messages,
        max_tokens=min(800, settings.AI_AGENT_MAX_OUTPUT_TOKENS),
        temperature=0.3,
    )
    if not raw:
        logger.info("Vision response empty or error meta=%s", meta)
        return None, meta
    max_log = 32_000
    raw_for_log = raw if len(raw) <= max_log else raw[:max_log] + "\n... [truncated for logs]"
    logger.info("Vision raw assistant text:\n%s", raw_for_log)
    try:
        # strip accidental fences
        cleaned = raw.strip()
        if cleaned.startswith("```"):
            cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
            cleaned = re.sub(r"\s*```$", "", cleaned)
        parsed = json.loads(cleaned)
        logger.info(
            "Vision parsed JSON: quality_ok=%s subject=%r hook_idea=%r",
            parsed.get("quality_ok"),
            parsed.get("subject"),
            parsed.get("hook_idea"),
        )
        return parsed, meta
    except json.JSONDecodeError as e:
        logger.warning("Vision JSON parse failed: %s", e)
        return None, {"parse_error": True, "raw": raw[:2000]}


async def load_few_shot_messages(
    session: AsyncSession,
    *,
    platform: CaptionPlatform,
    brand_voice_id: int,
    limit: int,
) -> list[dict[str, Any]]:
    q = (
        select(AiFewShot)
        .where(
            AiFewShot.platform == platform,
            AiFewShot.brand_voice_id == brand_voice_id,
        )
        .order_by(AiFewShot.created_at.desc())
        .limit(limit)
    )
    rows = list((await session.execute(q)).scalars().all())
    rows.reverse()
    messages: list[dict[str, Any]] = []
    for row in rows:
        messages.append(
            {
                "role": "user",
                "content": f"Subject/context: {row.media_subject}\nDraft caption:\n{row.original_caption}",
            }
        )
        messages.append({"role": "assistant", "content": row.approved_caption})
    return messages


async def generate_caption_text(
    session: AsyncSession,
    *,
    platform: CaptionPlatform,
    analysis_summary: str,
    brand_voice_id: int,
    instruction: str,
) -> tuple[Optional[str], dict[str, Any]]:
    bv = await session.get(BrandVoice, brand_voice_id)
    tone = bv.tone if bv else ""
    examples = list(bv.example_captions or []) if bv else []

    few = await load_few_shot_messages(
        session,
        platform=platform,
        brand_voice_id=brand_voice_id,
        limit=settings.AI_AGENT_FEW_SHOT_LIMIT,
    )

    messages: list[dict[str, Any]] = [
        {"role": "system", "content": agent_prompts.SHORT_FORM_AGENT_SYSTEM_PROMPT},
    ]
    messages.extend(few)
    messages.append(
        {
            "role": "user",
            "content": (
                f"Platform: {platform.value}\n"
                f"Brand tone: {tone}\n"
                f"Brand examples: {json.dumps(examples[:8], ensure_ascii=False)}\n"
                f"Media analysis summary:\n{analysis_summary}\n\n"
                f"{instruction}"
            ),
        }
    )
    return await anthropic_chat(
        session,
        model=settings.ANTHROPIC_MODEL_TEXT,
        messages=messages,
        max_tokens=settings.AI_AGENT_MAX_OUTPUT_TOKENS,
        temperature=0.6,
    )


async def ai_cost_last_30_days(session: AsyncSession) -> float:
    from datetime import datetime, timedelta, timezone

    since = datetime.now(timezone.utc) - timedelta(days=30)
    q = select(func.coalesce(func.sum(AiUsage.cost_usd), 0.0)).where(AiUsage.created_at >= since)
    row = (await session.execute(q)).scalar_one()
    return float(row or 0.0)


async def few_shot_count(session: AsyncSession) -> int:
    q = select(func.count()).select_from(AiFewShot)
    return int((await session.execute(q)).scalar_one() or 0)


async def send_startup_info(session: AsyncSession) -> str:
    enabled = settings.is_ai_agent_enabled()
    model_v = settings.ANTHROPIC_MODEL_VISION
    model_t = settings.ANTHROPIC_MODEL_TEXT
    fs = await few_shot_count(session)
    cost30 = await ai_cost_last_30_days(session)
    max_out = settings.AI_AGENT_MAX_OUTPUT_TOKENS
    context_pairs = min(settings.AI_AGENT_FEW_SHOT_LIMIT, fs)
    est_input = EST_SYSTEM_TOKENS + context_pairs * EST_PAIR_TOKENS * 2 + EST_USER_MSG_TOKENS
    est_output = max_out
    cost_per = (est_input / 1e6) * COST_PER_1M_INPUT + (est_output / 1e6) * COST_PER_1M_OUTPUT
    lines = [
        "Open SMM bot (re)started",
        "",
        "AI agent",
        f"- Enabled: {'yes' if enabled else 'no'}",
        f"- Vision model: {model_v}",
        f"- Text model: {model_t}",
        f"- Few-shot pairs in DB: {fs}",
        f"- Max output tokens: {max_out}",
        "",
        "Per caption request (approx)",
        f"- ~{est_input} input + ~{est_output} output tokens",
        f"- ~${cost_per:.4f} USD",
        "",
        "AI cost (last 30 days)",
        f"- ${cost30:.2f} USD",
    ]
    return "\n".join(lines)
