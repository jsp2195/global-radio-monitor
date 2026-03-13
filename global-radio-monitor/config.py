"""Application configuration loader and validator."""
from __future__ import annotations

from dataclasses import dataclass
import os
from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Config:
    """Strongly typed runtime configuration."""

    ANTHROPIC_API_KEY: str
    WHISPER_MODEL_SIZE: str
    WHISPER_DEVICE: str
    MAX_CONCURRENT_STREAMS: int
    MORNING_WINDOW_START_HOUR: int
    MORNING_WINDOW_END_HOUR: int
    STREAM_CAPTURE_DURATION_SECONDS: int
    DB_URL: str
    DIGEST_GENERATION_UTC_HOUR: int
    STATION_REFRESH_INTERVAL_HOURS: int
    MIN_STATION_VOTES: int
    DASHBOARD_PORT: int
    DASHBOARD_USERNAME: str
    DASHBOARD_PASSWORD: str
    SECRET_KEY: str
    ALERT_EMAIL: str | None
    SMTP_HOST: str | None
    SMTP_PORT: int
    SMTP_USERNAME: str | None
    SMTP_PASSWORD: str | None
    LOG_LEVEL: str


def _get_required(name: str, hint: str) -> str:
    """Return required env var or raise with setup guidance.

    Args:
        name: Environment variable name.
        hint: Setup hint appended in error message.

    Returns:
        Non-empty variable value.

    Raises:
        ValueError: If variable missing or blank.
    """
    value = os.getenv(name, "").strip()
    if not value:
        raise ValueError(f"Missing required env var {name}. {hint}")
    return value


def _get_int(name: str, default: int) -> int:
    """Parse integer environment variable.

    Args:
        name: Environment variable name.
        default: Fallback integer.

    Returns:
        Parsed integer value.

    Raises:
        ValueError: If provided value is not an integer.
    """
    raw = os.getenv(name)
    if raw is None or raw == "":
        return default
    try:
        return int(raw)
    except ValueError as exc:
        raise ValueError(f"{name} must be an integer, got {raw!r}") from exc


def _load_config() -> Config:
    """Load and validate all application configuration.

    Returns:
        A fully populated immutable Config object.

    Raises:
        ValueError: If required values are missing or invalid.
    """
    model = os.getenv("WHISPER_MODEL_SIZE", "medium")
    if model not in {"tiny", "base", "small", "medium", "large-v3"}:
        raise ValueError("WHISPER_MODEL_SIZE must be one of tiny, base, small, medium, large-v3")

    return Config(
        ANTHROPIC_API_KEY=_get_required("ANTHROPIC_API_KEY", "Set it in .env from Anthropic console."),
        WHISPER_MODEL_SIZE=model,
        WHISPER_DEVICE=os.getenv("WHISPER_DEVICE", "cpu"),
        MAX_CONCURRENT_STREAMS=_get_int("MAX_CONCURRENT_STREAMS", 50),
        MORNING_WINDOW_START_HOUR=_get_int("MORNING_WINDOW_START_HOUR", 6),
        MORNING_WINDOW_END_HOUR=_get_int("MORNING_WINDOW_END_HOUR", 9),
        STREAM_CAPTURE_DURATION_SECONDS=_get_int("STREAM_CAPTURE_DURATION_SECONDS", 3600),
        DB_URL=os.getenv("DB_URL", "sqlite+aiosqlite:///./data/radio_monitor.db"),
        DIGEST_GENERATION_UTC_HOUR=_get_int("DIGEST_GENERATION_UTC_HOUR", 14),
        STATION_REFRESH_INTERVAL_HOURS=_get_int("STATION_REFRESH_INTERVAL_HOURS", 24),
        MIN_STATION_VOTES=_get_int("MIN_STATION_VOTES", 0),
        DASHBOARD_PORT=_get_int("DASHBOARD_PORT", 8080),
        DASHBOARD_USERNAME=os.getenv("DASHBOARD_USERNAME", "admin"),
        DASHBOARD_PASSWORD=_get_required("DASHBOARD_PASSWORD", "Set a strong dashboard password in .env."),
        SECRET_KEY=_get_required("SECRET_KEY", "Generate with: openssl rand -hex 32"),
        ALERT_EMAIL=os.getenv("ALERT_EMAIL") or None,
        SMTP_HOST=os.getenv("SMTP_HOST") or None,
        SMTP_PORT=_get_int("SMTP_PORT", 587),
        SMTP_USERNAME=os.getenv("SMTP_USERNAME") or None,
        SMTP_PASSWORD=os.getenv("SMTP_PASSWORD") or None,
        LOG_LEVEL=os.getenv("LOG_LEVEL", "INFO").upper(),
    )


config = _load_config()
