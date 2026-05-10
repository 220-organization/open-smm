"""
Postiz public API: POST /upload then POST /posts (type: now).
Docs: https://docs.postiz.com/public-api/
"""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx

from app import settings
from app.services.posting.publisher import Publisher


class PostizPublisher(Publisher):
    def __init__(self) -> None:
        self._base = settings.POSTIZ_BASE_URL.rstrip("/")
        self._key = settings.POSTIZ_API_KEY
        self._ig = settings.POSTIZ_INSTAGRAM_INTEGRATION_ID
        self._tt = settings.POSTIZ_TIKTOK_INTEGRATION_ID

    def _headers(self) -> dict[str, str]:
        return {"Authorization": self._key, "Content-Type": "application/json"}

    async def _upload(self, client: httpx.AsyncClient, video_path: Path) -> dict[str, Any]:
        url = f"{self._base}/upload"
        with video_path.open("rb") as f:
            files = {"file": (video_path.name, f, "video/mp4")}
            resp = await client.post(url, headers={"Authorization": self._key}, files=files, timeout=300.0)
        resp.raise_for_status()
        return resp.json()

    def _post_payload(self, media: dict[str, Any], caption_ig: str, caption_tt: str) -> dict[str, Any]:
        now_iso = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
        posts: list[dict[str, Any]] = []
        if self._ig:
            posts.append(
                {
                    "integration": {"id": self._ig},
                    "value": [
                        {
                            "content": caption_ig,
                            "image": [{"id": media.get("id", "v1"), "path": media.get("path", "")}],
                        }
                    ],
                    "settings": {
                        "__type": settings.POSTIZ_INSTAGRAM_TYPE,
                        "post_type": settings.POSTIZ_INSTAGRAM_POST_TYPE,
                        "is_trial_reel": False,
                        "collaborators": [],
                    },
                }
            )
        if self._tt:
            posts.append(
                {
                    "integration": {"id": self._tt},
                    "value": [
                        {
                            "content": caption_tt,
                            "image": [{"id": media.get("id", "v1"), "path": media.get("path", "")}],
                        }
                    ],
                    "settings": {
                        "__type": "tiktok",
                        "privacy_level": "PUBLIC_TO_EVERYONE",
                        "duet": True,
                        "stitch": True,
                        "comment": True,
                        "autoAddMusic": "no",
                        "brand_content_toggle": False,
                        "brand_organic_toggle": False,
                        "video_made_with_ai": False,
                        "content_posting_method": "DIRECT_POST",
                    },
                }
            )
        return {
            "type": "now",
            "date": now_iso,
            "shortLink": False,
            "tags": [],
            "posts": posts,
        }

    async def publish_job(
        self,
        *,
        video_path: Path,
        caption_tiktok: str,
        caption_instagram: str,
    ) -> dict[str, Any]:
        if not self._base or not self._key:
            return {"ok": False, "error": "POSTIZ_BASE_URL or POSTIZ_API_KEY missing"}
        if not self._ig and not self._tt:
            return {
                "ok": False,
                "error": "No Postiz channels: set POSTIZ_INSTAGRAM_INTEGRATION_ID and/or POSTIZ_TIKTOK_INTEGRATION_ID in .env",
            }
        async with httpx.AsyncClient() as client:
            media = await self._upload(client, video_path)
            body = self._post_payload(media, caption_instagram, caption_tiktok)
            url = f"{self._base}/posts"
            resp = await client.post(url, headers=self._headers(), json=body, timeout=120.0)
            data: Any
            try:
                data = resp.json()
            except Exception:
                data = {"raw": resp.text}
            ok = resp.is_success
            return {"ok": ok, "status": resp.status_code, "response": data, "media": media}
