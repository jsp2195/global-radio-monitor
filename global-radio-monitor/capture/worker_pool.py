"""Asynchronous worker pool for station processing."""
from __future__ import annotations

import asyncio
import json
from datetime import datetime

from analysis.per_station import analyze_transcript, send_emergency_alert
from capture.stream import capture_stream_to_pcm
from config import config
from database.db import reset_station_failures, save_station_summary, save_transcript, update_station_failure
from stations.registry import load_station_cache, refresh_station_cache
from stations.scheduler import get_stations_entering_window, should_reset_daily_set
from transcription.whisper_engine import transcribe_pcm
from utils.logger import get_logger

logger = get_logger(__name__)


class StreamWorkerPool:
    """Orchestrates concurrent stream capture, transcription, and analysis."""

    def __init__(self) -> None:
        self.semaphore = asyncio.Semaphore(config.MAX_CONCURRENT_STREAMS)
        self.active_count = 0
        self.processed_today = 0
        self.news_found_today = 0
        self.dispatched_today: set[str] = set()
        self.last_reset = datetime.utcnow()
        self.start_time = datetime.utcnow()
        self.all_stations = load_station_cache()

    async def dispatch(self, station: dict) -> None:
        """Run end-to-end processing pipeline for one station."""
        start = datetime.utcnow()
        await self.semaphore.acquire()
        self.active_count += 1
        try:
            pcm = await asyncio.to_thread(capture_stream_to_pcm, station["url_resolved"], config.STREAM_CAPTURE_DURATION_SECONDS)
            if not pcm:
                station["consecutive_failures"] = int(station.get("consecutive_failures", 0)) + 1
                await update_station_failure(station["stationuuid"])
                return

            transcript = await asyncio.to_thread(transcribe_pcm, pcm, (station.get("language") or "")[:2])
            if transcript is None or transcript.get("word_count", 0) < 50:
                return

            analysis = await analyze_transcript(transcript, station)
            now = datetime.utcnow()
            await save_transcript(
                {
                    "station_uuid": station["stationuuid"],
                    "captured_date": now.date(),
                    "captured_at": now,
                    "language_detected": transcript.get("language_detected"),
                    "language_confidence": transcript.get("language_confidence"),
                    "word_count": transcript.get("word_count"),
                    "speech_ratio": transcript.get("speech_ratio"),
                    "segment_count": transcript.get("segment_count"),
                    "duration_seconds": transcript.get("duration_seconds"),
                    "full_text": transcript.get("text"),
                }
            )
            await save_station_summary(
                {
                    "station_uuid": station["stationuuid"],
                    "summary_date": now.date(),
                    "has_news": bool(analysis.get("has_news", False)),
                    "top_story": analysis.get("top_story"),
                    "headlines_json": json.dumps(analysis.get("headlines", []), ensure_ascii=False),
                    "news_density": analysis.get("news_density", 0.0),
                    "emergency_alerts": bool(analysis.get("emergency_alerts", False)),
                    "emergency_description": analysis.get("emergency_description"),
                    "transcript_quality": analysis.get("transcript_quality"),
                    "language_detected": analysis.get("language_detected"),
                    "processed_at": now,
                }
            )
            await reset_station_failures(station["stationuuid"])
            self.processed_today += 1
            if analysis.get("has_news"):
                self.news_found_today += 1
            if analysis.get("emergency_alerts"):
                await send_emergency_alert(analysis)
            logger.info("station processed", extra={"station": station.get("name"), "country": station.get("country"), "word_count": transcript.get("word_count"), "headlines": len(analysis.get("headlines", [])), "processing_seconds": (datetime.utcnow() - start).total_seconds()})
        finally:
            self.active_count -= 1
            self.semaphore.release()

    async def run_forever(self) -> None:
        """Run scheduler and cache-refresh loops indefinitely."""

        async def scheduler_loop() -> None:
            while True:
                if should_reset_daily_set(self.last_reset):
                    self.dispatched_today.clear()
                    self.last_reset = datetime.utcnow()
                new_stations = get_stations_entering_window(self.all_stations, self.dispatched_today)
                for station in new_stations:
                    self.dispatched_today.add(station["stationuuid"])
                    asyncio.create_task(self.dispatch(station))
                logger.info("dispatch cycle", extra={"dispatched": len(new_stations)})
                await asyncio.sleep(300)

        async def refresh_loop() -> None:
            while True:
                await asyncio.sleep(config.STATION_REFRESH_INTERVAL_HOURS * 3600)
                before = len(self.all_stations)
                await asyncio.to_thread(refresh_station_cache)
                self.all_stations = await asyncio.to_thread(load_station_cache)
                logger.info("station cache reloaded", extra={"before": before, "after": len(self.all_stations)})

        await asyncio.gather(scheduler_loop(), refresh_loop())

    def get_status(self) -> dict:
        """Return live worker-pool status metrics."""
        return {
            "active_streams": self.active_count,
            "stations_processed_today": self.processed_today,
            "stations_with_news_today": self.news_found_today,
            "uptime_hours": round((datetime.utcnow() - self.start_time).total_seconds() / 3600, 1),
            "whisper_model": config.WHISPER_MODEL_SIZE,
            "dispatched_today": len(self.dispatched_today),
        }
