"""Startup and runtime health checks."""
from __future__ import annotations

import asyncio
import subprocess
import time

from anthropic import Anthropic

from config import config
from transcription.whisper_engine import transcribe_pcm
from utils.logger import get_logger

logger = get_logger(__name__)


def _ffmpeg_ping(url: str, timeout: int) -> bool:
    """Run a short ffmpeg probe for stream health."""
    cmd = ["ffmpeg", "-t", "3", "-i", url, "-f", "s16le", "-ac", "1", "-ar", "16000", "pipe:1"]
    try:
        proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=timeout, check=False)
        return bool(proc.stdout)
    except Exception:
        return False


async def test_stream(url: str, timeout: int = 10) -> bool:
    """Check whether a stream emits bytes within timeout."""
    return await asyncio.wait_for(asyncio.to_thread(_ffmpeg_ping, url, timeout), timeout=timeout + 1)


async def validate_station_list(stations: list, max_concurrent: int = 100) -> list:
    """Validate liveness of station list concurrently."""
    sem = asyncio.Semaphore(max_concurrent)
    start = time.time()
    alive = []

    async def check(st: dict) -> None:
        async with sem:
            if await test_stream(st.get("url_resolved", "")):
                alive.append(st)

    await asyncio.gather(*(check(s) for s in stations))
    elapsed = time.time() - start
    total = len(stations)
    logger.info("station validation complete", extra={"tested": total, "alive": len(alive), "dead": total - len(alive), "alive_pct": round((len(alive) / total * 100), 2) if total else 0, "seconds": round(elapsed, 2)})
    return alive


async def check_anthropic_api() -> bool:
    """Validate Anthropic API key with a tiny request."""
    try:
        client = Anthropic(api_key=config.ANTHROPIC_API_KEY)
        await asyncio.to_thread(client.messages.create, model="claude-sonnet-4-20250514", max_tokens=1, messages=[{"role": "user", "content": "ping"}])
        logger.info("anthropic check passed")
        return True
    except Exception as exc:
        logger.error("anthropic check failed", extra={"error": str(exc)})
        return False


async def check_whisper_model() -> bool:
    """Validate local whisper model loading/transcription path."""
    try:
        silence = b"\x00\x00" * 16000
        await asyncio.to_thread(transcribe_pcm, silence)
        logger.info("whisper check passed")
        return True
    except Exception as exc:
        logger.error("whisper check failed", extra={"error": str(exc)})
        return False


async def run_startup_checks() -> bool:
    """Run startup health checks sequentially."""
    if not await check_anthropic_api():
        return False
    if not await check_whisper_model():
        return False
    return True
