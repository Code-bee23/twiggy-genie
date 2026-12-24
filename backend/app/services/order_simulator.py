from __future__ import annotations

import asyncio
import logging

from app.core.config import settings
from app.core.database import SessionLocal
from app.services.order_service import advance_order_statuses

logger = logging.getLogger("twiggy.simulator")


async def run_order_simulator(stop_event: asyncio.Event) -> None:
    """Background task that advances active orders through their lifecycle."""
    poll_interval = max(2, min(5, int(settings.order_stage_seconds) // 3 or 2))
    while not stop_event.is_set():
        try:
            db = SessionLocal()
            try:
                advanced = advance_order_statuses(db)
                if advanced:
                    logger.info("Order simulator advanced %d order(s).", advanced)
            finally:
                db.close()
        except Exception as exc:
            logger.exception("Order simulator error: %s", exc)
        try:
            await asyncio.wait_for(stop_event.wait(), timeout=poll_interval)
        except asyncio.TimeoutError:
            continue
