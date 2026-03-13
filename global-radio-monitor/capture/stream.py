"""Stream capture utilities using ffmpeg."""
from __future__ import annotations

import subprocess
import threading

from utils.logger import get_logger

logger = get_logger(__name__)


def capture_stream_to_pcm(stream_url: str, duration_seconds: int, timeout: int = 15) -> bytes | None:
    """Capture live stream to in-memory PCM bytes.

    Args:
        stream_url: Source stream URL.
        duration_seconds: Target capture duration.
        timeout: Seconds to wait for first byte.

    Returns:
        PCM bytes on success, otherwise None.
    """
    cmd = [
        "ffmpeg", "-reconnect", "1", "-reconnect_streamed", "1", "-reconnect_delay_max", "5",
        "-timeout", "15000000", "-i", stream_url, "-f", "s16le", "-acodec", "pcm_s16le",
        "-ar", "16000", "-ac", "1", "-t", str(duration_seconds), "pipe:1",
    ]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    killed = {"flag": False}

    def kill_if_hanging() -> None:
        if proc.poll() is None:
            killed["flag"] = True
            proc.kill()

    timer = threading.Timer(timeout, kill_if_hanging)
    timer.start()
    try:
        out, _ = proc.communicate()
    finally:
        timer.cancel()
    if killed["flag"]:
        logger.warning("capture timeout", extra={"url": stream_url, "duration": duration_seconds})
        return None
    if proc.returncode != 0 or not out:
        logger.warning("capture failed", extra={"url": stream_url, "duration": duration_seconds, "returncode": proc.returncode})
        return None
    logger.info("capture success", extra={"url": stream_url, "duration": duration_seconds, "bytes": len(out)})
    return out


def estimate_audio_duration(pcm_bytes: bytes, sample_rate: int = 16000) -> float:
    """Estimate PCM duration from byte length.

    Args:
        pcm_bytes: Raw PCM bytes.
        sample_rate: Sample rate.

    Returns:
        Duration in seconds.
    """
    return len(pcm_bytes) / (sample_rate * 2)
