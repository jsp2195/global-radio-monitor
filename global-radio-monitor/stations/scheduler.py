"""Station dispatch scheduling rules."""
from __future__ import annotations

from datetime import datetime

import pytz

from config import config


def is_in_morning_window(station: dict) -> bool:
    """Check if a station is currently in local morning window.

    Args:
        station: Station metadata dictionary.

    Returns:
        True if local time is inside configured morning window.
    """
    tz_name = station.get("timezone_resolved") or "UTC"
    try:
        zone = pytz.timezone(tz_name)
    except Exception:
        zone = pytz.UTC
    local_hour = datetime.now(zone).hour
    return config.MORNING_WINDOW_START_HOUR <= local_hour < config.MORNING_WINDOW_END_HOUR


def get_stations_entering_window(all_stations: list, dispatched_today: set) -> list[dict]:
    """Select stations eligible for dispatch in O(n) time."""
    return [
        s
        for s in all_stations
        if is_in_morning_window(s)
        and s.get("stationuuid") not in dispatched_today
        and not s.get("is_dead", False)
        and int(s.get("consecutive_failures", 0)) < 3
    ]


def should_reset_daily_set(last_reset_utc: datetime) -> bool:
    """Determine whether UTC day changed since last reset."""
    return datetime.utcnow().date() > last_reset_utc.date()
