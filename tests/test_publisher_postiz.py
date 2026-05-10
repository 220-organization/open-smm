from pathlib import Path

import httpx
import pytest
import respx

from app.services.posting.postiz_client import PostizPublisher


@pytest.mark.asyncio
@respx.mock
async def test_postiz_publish_calls_upload_and_posts(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("POSTIZ_BASE_URL", "https://api.postiz.com/public/v1")
    monkeypatch.setenv("POSTIZ_API_KEY", "k")
    monkeypatch.setenv("POSTIZ_INSTAGRAM_INTEGRATION_ID", "ig1")
    monkeypatch.setenv("POSTIZ_TIKTOK_INTEGRATION_ID", "tt1")
    from app import settings as s

    s.POSTIZ_BASE_URL = "https://api.postiz.com/public/v1"
    s.POSTIZ_API_KEY = "k"
    s.POSTIZ_INSTAGRAM_INTEGRATION_ID = "ig1"
    s.POSTIZ_TIKTOK_INTEGRATION_ID = "tt1"

    vid = tmp_path / "v.mp4"
    vid.write_bytes(b"not a real mp4 but upload mocked")

    respx.post("https://api.postiz.com/public/v1/upload").mock(
        return_value=httpx.Response(200, json={"id": "m1", "path": "https://uploads.example/x.mp4"}),
    )
    route = respx.post("https://api.postiz.com/public/v1/posts").mock(return_value=httpx.Response(200, json={"id": "p1"}))

    pub = PostizPublisher()
    r = await pub.publish_job(
        video_path=vid,
        caption_tiktok="tt",
        caption_instagram="ig",
    )
    assert r["ok"] is True
    assert route.called
    body = route.calls[0].request.content.decode()
    assert "ig1" in body and "tt1" in body
