"""Application entrypoint for global radio monitor."""
from __future__ import annotations

import asyncio
import signal
from datetime import datetime

import uvicorn
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger

from analysis.global_digest import generate_daily_digest
from capture.worker_pool import StreamWorkerPool
from config import config
from dashboard.server import app, set_worker_pool
from database.db import init_db
from stations.registry import load_station_cache, refresh_station_cache
from utils.health import run_startup_checks
from utils.logger import get_logger

logger = get_logger(__name__)


async def _run_api() -> None:
    """Run uvicorn server as async task."""
    server = uvicorn.Server(uvicorn.Config(app, host="0.0.0.0", port=config.DASHBOARD_PORT, log_level="info"))
    await server.serve()


async def main() -> None:
    """Initialize system services and run forever until shutdown signal."""
    await init_db()
    if not await run_startup_checks():
        raise RuntimeError("Startup checks failed")
    stations = await asyncio.to_thread(load_station_cache)

    pool = StreamWorkerPool()
    set_worker_pool(pool)

    scheduler = AsyncIOScheduler(timezone="UTC")
    scheduler.add_job(generate_daily_digest, CronTrigger(hour=config.DIGEST_GENERATION_UTC_HOUR), kwargs={"date": datetime.utcnow().date().isoformat()})
    scheduler.add_job(refresh_station_cache, IntervalTrigger(hours=config.STATION_REFRESH_INTERVAL_HOURS))
    scheduler.start()

    print(
        "╔══════════════════════════════════════════╗\n"
        "║     GLOBAL RADIO MONITOR — STARTED       ║\n"
        "╠══════════════════════════════════════════╣\n"
        f"║  Stations loaded:    {len(stations):<19}║\n"
        f"║  Whisper model:      {config.WHISPER_MODEL_SIZE} ({config.WHISPER_DEVICE.upper()}){' ' * (11-len(config.WHISPER_MODEL_SIZE))}║\n"
        f"║  Max concurrent:     {config.MAX_CONCURRENT_STREAMS:<19}║\n"
        f"║  Morning window:     {config.MORNING_WINDOW_START_HOUR:02d}:00 – {config.MORNING_WINDOW_END_HOUR:02d}:00 local ║\n"
        f"║  Dashboard:          http://0.0.0.0:{config.DASHBOARD_PORT:<9}║\n"
        f"║  Digest generated:   Daily at {config.DIGEST_GENERATION_UTC_HOUR:02d}:00 UTC  ║\n"
        "╚══════════════════════════════════════════╝"
    )

    stop = asyncio.Event()

    def _signal_handler() -> None:
        stop.set()

    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, _signal_handler)

    api_task = asyncio.create_task(_run_api())
    worker_task = asyncio.create_task(pool.run_forever())
    await stop.wait()

    logger.info("shutdown requested")
    worker_task.cancel()
    await asyncio.sleep(min(60, max(0, pool.active_count * 2)))
    api_task.cancel()
    scheduler.shutdown(wait=False)


if __name__ == "__main__":
    asyncio.run(main())
