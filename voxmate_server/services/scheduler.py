"""
Background scheduler — periodically checks upcoming events and pre-generates audio.
Runs in the FastAPI lifespan. No external dependency; uses asyncio.
"""
import asyncio
import logging
from datetime import datetime, timedelta

from services.mock_events import get_upcoming_events

logger = logging.getLogger("voxmate.scheduler")

# Pre-generate for events within this many minutes
PRE_GEN_WINDOW_MINUTES = 30
# Check interval (seconds)
CHECK_INTERVAL_SECONDS = 180  # 3 minutes


async def _pre_generate():
    """Find upcoming events and pre-generate their reminder audio."""
    from services.reminder import generate_reminder

    try:
        events = get_upcoming_events(hours=2)
        now = datetime.now()
        for event in events:
            event_time = datetime.fromisoformat(event["time"])
            minutes_until = (event_time - now).total_seconds() / 60
            if 0 < minutes_until <= PRE_GEN_WINDOW_MINUTES:
                logger.info(f"Pre-generating: {event['title']} (in {minutes_until:.0f}min)")
                result = generate_reminder(event)
                if result.get("cached"):
                    logger.info(f"  -> cached: {result['audio_url']}")
                else:
                    logger.info(f"  -> generated: {result['audio_url']}")
    except Exception as e:
        logger.error(f"Scheduler error: {e}")


async def scheduler_loop():
    """Run pre-generation checks periodically."""
    logger.info(f"Scheduler started (check every {CHECK_INTERVAL_SECONDS}s, "
                f"window {PRE_GEN_WINDOW_MINUTES}min)")
    while True:
        await asyncio.sleep(CHECK_INTERVAL_SECONDS)
        await _pre_generate()


async def start_scheduler():
    """Launch the scheduler as a background task."""
    asyncio.create_task(scheduler_loop())
    logger.info("Background scheduler task created")


def start_scheduler_sync():
    """Synchronous wrapper to start scheduler in the existing event loop."""
    try:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            loop.create_task(scheduler_loop())
            logger.info("Scheduler attached to running event loop")
        else:
            loop.run_until_complete(scheduler_loop())
    except RuntimeError:
        # No event loop yet — this is fine, FastAPI will create one
        pass
