"""
Poll Postiz analytics periodically (stub — extend when analytics endpoint is wired).
"""
from __future__ import annotations

import asyncio
import logging

from app import settings

logger = logging.getLogger(__name__)


async def metrics_poll_loop(stop: asyncio.Event, interval_sec: float = 3600.0) -> None:
    while not stop.is_set():
        try:
            await asyncio.wait_for(stop.wait(), timeout=interval_sec)
        except asyncio.TimeoutError:
            if not settings.POSTIZ_BASE_URL:
                continue
            # Placeholder: fetch /analytics when Postiz response shape is known.
            logger.debug("metrics poll tick (no-op)")
