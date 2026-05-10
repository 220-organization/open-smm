"""
Optional async hook to send Markdown messages to the owner Telegram chat (billing alerts, startup info).
Set from app lifespan after the bot Application is ready.
"""
from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Optional

_owner_notify: Optional[Callable[[str], Awaitable[None]]] = None


def set_owner_notifier(fn: Callable[[str], Awaitable[None]] | None) -> None:
    global _owner_notify
    _owner_notify = fn


async def notify_owner(text: str) -> None:
    if _owner_notify is None:
        return
    await _owner_notify(text)
