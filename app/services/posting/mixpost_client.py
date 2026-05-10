"""
Mixpost publisher stub — implement HTTP client when Mixpost API is finalized.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from app.services.posting.publisher import Publisher


class MixpostPublisher(Publisher):
    async def publish_job(
        self,
        *,
        video_path: Path,
        caption_tiktok: str,
        caption_instagram: str,
    ) -> dict[str, Any]:
        raise NotImplementedError("MixpostPublisher is a stub; use PostizPublisher or extend this class.")
