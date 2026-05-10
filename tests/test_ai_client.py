import httpx
import pytest
import respx
from unittest.mock import AsyncMock, MagicMock

from app.services import ai_client


def test_is_anthropic_billing_error() -> None:
    assert ai_client.is_anthropic_billing_error(402, "credit balance is too low")
    assert not ai_client.is_anthropic_billing_error(500, "credit balance is too low")
    assert not ai_client.is_anthropic_billing_error(402, "random")


@pytest.mark.asyncio
@respx.mock
async def test_anthropic_chat_records_usage(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AI_AGENT_ENABLED", "1")
    from app import settings as settings_mod

    monkeypatch.setattr(settings_mod, "ANTHROPIC_API_KEY", "test-key")

    respx.post("https://api.anthropic.com/v1/chat/completions").mock(
        return_value=httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": "hello"}}],
                "usage": {"input_tokens": 1000, "output_tokens": 500},
            },
        )
    )
    session = MagicMock()
    session.commit = AsyncMock()
    text, meta = await ai_client.anthropic_chat(
        session,
        model="claude-sonnet-4-6",
        messages=[{"role": "user", "content": "hi"}],
        max_tokens=100,
    )
    assert text == "hello"
    assert "usage" in meta
    session.add.assert_called_once()
    cost_arg = session.add.call_args[0][0]
    assert cost_arg.input_tokens == 1000
    assert cost_arg.output_tokens == 500
    expected = (1000 / 1e6) * 3 + (500 / 1e6) * 15
    assert abs(cost_arg.cost_usd - expected) < 1e-9


@pytest.mark.asyncio
@respx.mock
async def test_billing_error_no_usage(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AI_AGENT_ENABLED", "1")
    from app import settings as settings_mod

    monkeypatch.setattr(settings_mod, "ANTHROPIC_API_KEY", "test-key")
    ai_client._last_billing_alert_at = 0.0

    respx.post("https://api.anthropic.com/v1/chat/completions").mock(
        return_value=httpx.Response(402, text="credit balance is too low"),
    )
    session = MagicMock()
    session.commit = AsyncMock()
    text, _meta = await ai_client.anthropic_chat(
        session,
        model="claude-sonnet-4-6",
        messages=[{"role": "user", "content": "hi"}],
        max_tokens=100,
    )
    assert text is None
    session.add.assert_not_called()


@pytest.mark.asyncio
async def test_ai_agent_disabled(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AI_AGENT_ENABLED", "0")
    session = MagicMock()
    text, meta = await ai_client.anthropic_chat(
        session,
        model="claude-sonnet-4-6",
        messages=[{"role": "user", "content": "hi"}],
        max_tokens=10,
    )
    assert text is None
    assert meta.get("disabled") is True
