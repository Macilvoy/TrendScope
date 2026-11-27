import asyncio
import logging
from apscheduler.schedulers.background import BackgroundScheduler
from .config import settings
from .database import SessionLocal
from .collectors.service import run_platform_collection

log = logging.getLogger(__name__)
scheduler = BackgroundScheduler(timezone="UTC")

def _run(platform: str, session_factory=SessionLocal):
    async def task():
        db = session_factory()
        try:
            return await run_platform_collection(platform, db)
        finally:
            db.close()
    try:
        asyncio.run(task())
    except Exception:
        log.exception("Scheduled %s collector crashed", platform)

def start_scheduler(session_factory=SessionLocal):
    if not settings.collection_enabled:
        return
    minutes = max(5, settings.collection_interval_minutes)
    if settings.roblox_discovery_enabled:
        scheduler.add_job(_run, "interval", minutes=minutes, args=["roblox", session_factory], id="roblox_collection", replace_existing=True, max_instances=1)
    if settings.fortnite_discovery_enabled:
        scheduler.add_job(_run, "interval", minutes=minutes, args=["fortnite", session_factory], id="fortnite_collection", replace_existing=True, max_instances=1)
    scheduler.start()

def stop_scheduler():
    if scheduler.running:
        scheduler.shutdown(wait=False)
