"""
End-to-end pipeline for a media job (download → analyze → render → captions → owner approval).
"""
from __future__ import annotations

import asyncio
import subprocess
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from telegram import Bot, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.constants import ParseMode

from app import settings
from app.db import async_session_factory
from app.models import (
    Approval,
    Caption,
    JobStatus,
    MediaAnalysis,
    MediaJob,
    Post,
    PostPlatform,
    RenderedVideo,
)
from app.services import caption_generator, media_analyzer
from app.services.brand_voice import get_active_brand_voice_id
from app.services.media_downloader import download_telegram_files
from app.services.posting.postiz_client import PostizPublisher
from app.services.video_renderer import render_vertical_mp4


def _sniff_is_jpeg(path: Path) -> bool:
    try:
        return path.read_bytes()[:2] == b"\xff\xd8"
    except OSError:
        return False


def _sniff_is_mp4(path: Path) -> bool:
    try:
        head = path.read_bytes(32)
    except OSError:
        return False
    return b"ftyp" in head[:12]


def _extract_video_frame_sync(video_path: Path, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "ffmpeg",
        "-y",
        "-ss",
        "1",
        "-i",
        str(video_path),
        "-vframes",
        "1",
        str(dest),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr[-1500:])


async def extract_video_frame(video_path: Path, dest: Path) -> None:
    await asyncio.to_thread(_extract_video_frame_sync, video_path, dest)


async def run_job_pipeline(job_id: int, bot: Bot) -> None:
    async with async_session_factory() as session:
        job = await session.get(MediaJob, job_id)
        if job is None:
            return

        brand_voice_id = await get_active_brand_voice_id(session)

        try:
            job.status = JobStatus.downloading
            await session.commit()

            raw_dir = await download_telegram_files(
                bot,
                job_id,
                job.telegram_file_ids,
                extensions=[".bin"] * len(job.telegram_file_ids),
            )
            job.raw_dir = str(raw_dir)
            await session.commit()

            files = sorted(raw_dir.iterdir())
            if not files:
                raise RuntimeError("No files downloaded")

            primary = files[0]
            if _sniff_is_jpeg(primary):
                primary = primary.rename(primary.with_suffix(".jpg"))
            elif _sniff_is_mp4(primary):
                primary = primary.rename(primary.with_suffix(".mp4"))

            image_for_analysis = primary
            if primary.suffix.lower() in (".mp4", ".mov", ".webm", ".mkv"):
                frame_path = raw_dir / "frame.jpg"
                await extract_video_frame(primary, frame_path)
                image_for_analysis = frame_path

            job.status = JobStatus.analyzing
            await session.commit()

            if not settings.is_ai_agent_enabled():
                await _reply_source(bot, job, "AI agent disabled")
                job.status = JobStatus.failed
                job.error_message = "AI_AGENT_ENABLED=0"
                await session.commit()
                return

            analysis, meta = await media_analyzer.analyze_job_media(
                session, job, image_for_analysis, brand_voice_id=brand_voice_id
            )
            if analysis is None:
                job.status = JobStatus.failed
                job.error_message = str(meta)[:2000]
                await session.commit()
                return

            if not analysis.quality_ok:
                job.status = JobStatus.needs_clarification
                await session.commit()
                await _reply_source(
                    bot,
                    job,
                    "Media looks low quality or unclear. Please send a clearer photo or video (better light, sharper focus).",
                )
                return

            hook = (analysis.hook_idea or analysis.subject or "Watch this")[:80]
            job.status = JobStatus.rendering
            await session.commit()

            out_mp4 = settings.JOBS_BASE_DIR / str(job_id) / "output" / "final.mp4"
            render_meta = await asyncio.to_thread(
                render_vertical_mp4,
                input_path=primary,
                output_path=out_mp4,
                duration_sec=settings.RENDER_DURATION_SEC,
                hook_text=hook,
            )

            rv = RenderedVideo(
                job_id=job.id,
                mp4_path=str(out_mp4),
                duration_sec=float(render_meta["duration_sec"]),
                width=int(render_meta["width"]),
                height=int(render_meta["height"]),
                render_params=render_meta,
                byte_size=int(render_meta.get("byte_size") or 0),
            )
            session.add(rv)

            job.status = JobStatus.captioning
            await session.commit()

            await session.refresh(analysis)
            await caption_generator.generate_and_store_captions(
                session,
                job_id=job.id,
                analysis=analysis,
                brand_voice_id=brand_voice_id,
            )

            job.status = JobStatus.awaiting_approval
            appr = Approval(job_id=job.id, owner_chat_id=settings.TELEGRAM_OWNER_CHAT_ID)
            session.add(appr)
            await session.commit()

            await session.refresh(job, ["captions"])
            caps = {c.platform.value: c for c in job.captions}
            tt = caps.get("tiktok")
            ig = caps.get("instagram")
            text = _format_approval_message(tt, ig)
            keyboard = InlineKeyboardMarkup(
                [
                    [
                        InlineKeyboardButton(
                            "YES — Post to Instagram & TikTok",
                            callback_data=f"yes_post:{job.id}",
                        )
                    ],
                    [InlineKeyboardButton("Regenerate", callback_data=f"regen:{job.id}")],
                    [InlineKeyboardButton("Reject", callback_data=f"reject:{job.id}")],
                ]
            )
            msg = await bot.send_message(
                chat_id=settings.TELEGRAM_OWNER_CHAT_ID,
                text=text,
                parse_mode=ParseMode.HTML,
                reply_markup=keyboard,
            )
            appr.telegram_message_id = msg.message_id
            await session.commit()

            await bot.send_video(
                chat_id=settings.TELEGRAM_OWNER_CHAT_ID,
                video=str(out_mp4),
                caption="Rendered preview (9:16)",
                reply_to_message_id=msg.message_id,
            )

        except Exception as e:  # noqa: BLE001
            job.status = JobStatus.failed
            job.error_message = str(e)[:4000]
            await session.commit()
            try:
                await _reply_source(bot, job, f"Pipeline failed: {e}")
            except Exception:
                pass


async def _reply_source(bot: Bot, job: MediaJob, text: str) -> None:
    await bot.send_message(chat_id=job.source_chat_id, text=text, reply_to_message_id=job.source_message_id)


def _format_approval_message(tt: Caption | None, ig: Caption | None) -> str:
    parts = ["<b>Approval required</b>", ""]
    parts.append("<b>TikTok</b>")
    parts.append(tt.body if tt else "(missing)")
    if tt and tt.hashtags:
        parts.append(" ".join(tt.hashtags))
    if tt and tt.suggested_sound:
        parts.append(f"<i>{tt.suggested_sound}</i>")
    parts.append("")
    parts.append("<b>Instagram Reels</b>")
    parts.append(ig.body if ig else "(missing)")
    if ig and ig.hashtags:
        parts.append(" ".join(ig.hashtags))
    if ig and ig.suggested_sound:
        parts.append(f"<i>{ig.suggested_sound}</i>")
    parts.append("")
    parts.append('Tap <b>YES — Post</b> only if you approve (explicit YES).')
    return "\n".join(parts)


async def publish_approved_job(job_id: int, bot: Bot) -> None:
    async with async_session_factory() as session:
        q = await session.execute(
            select(MediaJob)
            .options(selectinload(MediaJob.captions), selectinload(MediaJob.video))
            .where(MediaJob.id == job_id)
        )
        job = q.scalar_one_or_none()
        if job is None or job.video is None:
            return
        existing = await session.execute(select(Post).where(Post.job_id == job_id))
        if existing.scalars().first() is not None:
            await bot.send_message(
                chat_id=settings.TELEGRAM_OWNER_CHAT_ID,
                text=f"Job #{job_id} already has post rows; skipping duplicate publish.",
            )
            return
        caps = {c.platform.value: c for c in job.captions}
        tt = caps.get("tiktok")
        ig = caps.get("instagram")
        publisher = PostizPublisher()
        result = await publisher.publish_job(
            video_path=Path(job.video.mp4_path),
            caption_tiktok=tt.body if tt else "",
            caption_instagram=ig.body if ig else "",
        )
        job.status = JobStatus.posted if result.get("ok") else JobStatus.failed
        if not result.get("ok"):
            job.error_message = str(result.get("response", result))[:4000]
        await session.commit()

        if result.get("ok"):
            resp = result.get("response") or {}
            pid = str(resp.get("id", "")) if isinstance(resp, dict) else ""
            for platform in (PostPlatform.instagram, PostPlatform.tiktok):
                session.add(
                    Post(
                        job_id=job.id,
                        platform=platform,
                        postiz_post_id=pid or None,
                        external_url=None,
                        status="posted",
                        raw_response=resp if isinstance(resp, dict) else {"raw": resp},
                    )
                )
            await session.commit()

        try:
            await bot.send_message(
                chat_id=settings.TELEGRAM_OWNER_CHAT_ID,
                text=f"Post result job #{job_id}: {result}",
            )
        except Exception:
            pass


def schedule_job(job_id: int, bot: Bot) -> None:
    loop = asyncio.get_running_loop()
    loop.create_task(run_job_pipeline(job_id, bot))
