from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any


class Publisher(ABC):
    @abstractmethod
    async def publish_job(
        self,
        *,
        video_path: Path,
        caption_tiktok: str,
        caption_instagram: str,
    ) -> dict[str, Any]:
        """Publish to Instagram + TikTok. Returns structured result per platform."""
