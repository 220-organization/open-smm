import pytest

from app.models import CaptionPlatform
from app.services import media_analyzer


@pytest.mark.asyncio
async def test_parse_caption_body_tiktok() -> None:
    raw = "Hook line here\nCTA: follow me\n#fyp #viral #test\nSOUND: upbeat drill"
    body, tags, sound = media_analyzer.parse_caption_body(raw, CaptionPlatform.tiktok)
    assert "Hook" in body
    assert "#fyp" in tags
    assert sound and "drill" in sound
