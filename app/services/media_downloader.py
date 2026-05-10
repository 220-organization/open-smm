from __future__ import annotations

from pathlib import Path
from typing import Sequence

from telegram import Bot

from app import settings


async def download_telegram_files(
    bot: Bot,
    job_id: int,
    file_ids: Sequence[str],
    *,
    extensions: Sequence[str] | None = None,
) -> Path:
    """
    Download Telegram files to var/jobs/<job_id>/raw/ and return the raw directory.
    """
    base = settings.JOBS_BASE_DIR / str(job_id) / "raw"
    base.mkdir(parents=True, exist_ok=True)
    for i, fid in enumerate(file_ids):
        tg_file = await bot.get_file(fid)
        ext = ".bin"
        if extensions and i < len(extensions):
            ext = extensions[i]
        dest = base / f"file_{i}{ext}"
        await tg_file.download_to_drive(custom_path=dest.as_posix())
    return base
