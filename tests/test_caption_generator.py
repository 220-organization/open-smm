from unittest.mock import AsyncMock

import pytest

from app.models import AiFewShot, CaptionPlatform


@pytest.mark.asyncio
async def test_few_shot_messages_order() -> None:
    from app.services import ai_client

    row1 = AiFewShot(
        id=1,
        brand_voice_id=1,
        platform=CaptionPlatform.tiktok,
        media_subject="sunset",
        original_caption="draft",
        approved_caption="final",
    )

    class _Res:
        def scalars(self) -> "_Res":
            return self

        def all(self) -> list[AiFewShot]:
            return [row1]

    s = AsyncMock()
    s.execute = AsyncMock(return_value=_Res())

    msgs = await ai_client.load_few_shot_messages(
        s, platform=CaptionPlatform.tiktok, brand_voice_id=1, limit=10
    )
    assert msgs[0]["role"] == "user"
    assert "sunset" in msgs[0]["content"]
    assert msgs[1]["role"] == "assistant"
    assert msgs[1]["content"] == "final"
