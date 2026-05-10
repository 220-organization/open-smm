"""
Telegram bot: media from source group triggers the short-form pipeline.
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import select
from telegram import Update
from telegram.ext import Application, CallbackQueryHandler, CommandHandler, ContextTypes, MessageHandler, filters

from app import settings
from app.db import async_session_factory
from app.jobs.job_runner import publish_approved_job, schedule_job
from app.models import (
    AiFewShot,
    Approval,
    ApprovalDecision,
    Caption,
    JobStatus,
    MediaJob,
    caption_platform_enum,
)
from app.services.brand_voice import get_active_brand_voice_id
from app.telegram_notifier import set_owner_notifier

logger = logging.getLogger(__name__)

_application: Optional[Application] = None


def build_application() -> Application:
    app = Application.builder().token(settings.TELEGRAM_BOT_TOKEN).build()

    async def start_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if update.effective_message:
            await update.effective_message.reply_text("Open SMM bot is running.")

    async def on_media(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if not update.message or not update.effective_chat:
            return
        if update.effective_chat.id != settings.TELEGRAM_SOURCE_CHAT_ID:
            return

        file_ids: list[str] = []
        if update.message.photo:
            file_ids.append(update.message.photo[-1].file_id)
        elif update.message.video:
            file_ids.append(update.message.video.file_id)
        elif update.message.document and update.message.document.mime_type and update.message.document.mime_type.startswith(
            "video/"
        ):
            file_ids.append(update.message.document.file_id)
        else:
            await update.message.reply_text("Unsupported media type. Send a photo or video.")
            return

        await update.message.reply_text(settings.PROCESSING_MESSAGE)

        async with async_session_factory() as session:
            job = MediaJob(
                source_chat_id=update.effective_chat.id,
                source_message_id=update.message.message_id,
                telegram_file_ids=file_ids,
                status=JobStatus.pending,
            )
            session.add(job)
            await session.commit()
            await session.refresh(job)
            jid = job.id

        schedule_job(jid, context.bot)

    async def on_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        q = update.callback_query
        if not q or not q.data:
            return
        await q.answer()
        data = q.data
        if data.startswith("yes_post:"):
            job_id = int(data.split(":", 1)[1])
            async with async_session_factory() as session:
                appr = await session.get(Approval, job_id)
                job = await session.get(MediaJob, job_id)
                if appr is None or job is None:
                    if q.message:
                        await q.message.reply_text("Job not found.")
                    return
                appr.decision = ApprovalDecision.approved
                appr.decided_at = datetime.now(timezone.utc)
                brand_id = await get_active_brand_voice_id(session)
                res = await session.execute(select(Caption).where(Caption.job_id == job_id))
                for c in res.scalars().all():
                    session.add(
                        AiFewShot(
                            brand_voice_id=brand_id,
                            platform=caption_platform_enum(c.platform),
                            media_subject=job.raw_dir or "",
                            original_caption=c.body,
                            approved_caption=c.body,
                        )
                    )
                await session.commit()
            pub = await publish_approved_job(job_id, context.bot)
            await q.edit_message_reply_markup(reply_markup=None)
            if q.message:
                if pub.get("ok"):
                    await q.message.reply_text(
                        f"✅ Job #{job_id}: опубліковано через Postiz / published via Postiz."
                    )
                else:
                    detail = pub.get("error") or str(pub)[:800]
                    await q.message.reply_text(
                        f"⚠️ Job #{job_id}: схвалення збережено, публікація не вдалась.\n"
                        f"Approval saved, publish failed.\n\n{detail}\n\n"
                        "Перевірте POSTIZ_BASE_URL, POSTIZ_API_KEY, POSTIZ_INSTAGRAM_INTEGRATION_ID у .env.\n"
                        "Check those env vars; see README → Instagram via Postiz."
                    )
        elif data.startswith("regen:"):
            job_id = int(data.split(":", 1)[1])
            async with async_session_factory() as session:
                job = await session.get(MediaJob, job_id)
                if job:
                    job.status = JobStatus.pending
                    await session.commit()
            schedule_job(job_id, context.bot)
            if q.message:
                await q.message.reply_text(f"Regenerating job #{job_id}…")
        elif data.startswith("reject:"):
            job_id = int(data.split(":", 1)[1])
            async with async_session_factory() as session:
                appr = await session.get(Approval, job_id)
                job = await session.get(MediaJob, job_id)
                if appr:
                    appr.decision = ApprovalDecision.rejected
                    appr.decided_at = datetime.now(timezone.utc)
                if job:
                    job.status = JobStatus.rejected
                await session.commit()
            if q.message:
                await q.message.reply_text(f"Rejected job #{job_id}.")

    src = settings.TELEGRAM_SOURCE_CHAT_ID
    media_filter = filters.PHOTO | filters.VIDEO | filters.Document.ALL
    if src:
        app.add_handler(MessageHandler(media_filter & filters.Chat(chat_id=src), on_media))
    app.add_handler(CommandHandler("start", start_cmd))
    app.add_handler(CallbackQueryHandler(on_callback, pattern=r"^(yes_post|regen|reject):"))
    return app


async def _owner_notify(text: str) -> None:
    if not settings.TELEGRAM_BOT_TOKEN or not settings.TELEGRAM_OWNER_CHAT_ID:
        return
    app = _application
    if app is None or app.bot is None:
        return
    await app.bot.send_message(chat_id=settings.TELEGRAM_OWNER_CHAT_ID, text=text)


async def start_telegram(application: Application) -> None:
    global _application
    _application = application
    set_owner_notifier(_owner_notify)
    await application.initialize()
    await application.start()
    await application.updater.start_polling(allowed_updates=Update.ALL_TYPES)


async def stop_telegram(application: Application) -> None:
    await application.updater.stop()
    await application.stop()
    await application.shutdown()
    set_owner_notifier(None)
