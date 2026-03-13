"""Station registry loading and timezone resolution."""
from __future__ import annotations

import json
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import pytz
import requests
from timezonefinder import TimezoneFinder

from config import config
from utils.logger import get_logger

logger = get_logger(__name__)
_tzf = TimezoneFinder()

COUNTRY_TIMEZONES = {
    "AD": "Europe/Andorra", "AE": "Asia/Dubai", "AF": "Asia/Kabul", "AG": "America/Antigua", "AI": "America/Anguilla", "AL": "Europe/Tirane", "AM": "Asia/Yerevan", "AO": "Africa/Luanda", "AQ": "Antarctica/McMurdo", "AR": "America/Argentina/Buenos_Aires", "AS": "Pacific/Pago_Pago", "AT": "Europe/Vienna", "AU": "Australia/Sydney", "AW": "America/Aruba", "AX": "Europe/Mariehamn", "AZ": "Asia/Baku", "BA": "Europe/Sarajevo", "BB": "America/Barbados", "BD": "Asia/Dhaka", "BE": "Europe/Brussels", "BF": "Africa/Ouagadougou", "BG": "Europe/Sofia", "BH": "Asia/Bahrain", "BI": "Africa/Bujumbura", "BJ": "Africa/Porto-Novo", "BL": "America/St_Barthelemy", "BM": "Atlantic/Bermuda", "BN": "Asia/Brunei", "BO": "America/La_Paz", "BQ": "America/Kralendijk", "BR": "America/Sao_Paulo", "BS": "America/Nassau", "BT": "Asia/Thimphu", "BW": "Africa/Gaborone", "BY": "Europe/Minsk", "BZ": "America/Belize", "CA": "America/Toronto", "CC": "Indian/Cocos", "CD": "Africa/Kinshasa", "CF": "Africa/Bangui", "CG": "Africa/Brazzaville", "CH": "Europe/Zurich", "CI": "Africa/Abidjan", "CK": "Pacific/Rarotonga", "CL": "America/Santiago", "CM": "Africa/Douala", "CN": "Asia/Shanghai", "CO": "America/Bogota", "CR": "America/Costa_Rica", "CU": "America/Havana", "CV": "Atlantic/Cape_Verde", "CW": "America/Curacao", "CX": "Indian/Christmas", "CY": "Asia/Nicosia", "CZ": "Europe/Prague", "DE": "Europe/Berlin", "DJ": "Africa/Djibouti", "DK": "Europe/Copenhagen", "DM": "America/Dominica", "DO": "America/Santo_Domingo", "DZ": "Africa/Algiers", "EC": "America/Guayaquil", "EE": "Europe/Tallinn", "EG": "Africa/Cairo", "EH": "Africa/El_Aaiun", "ER": "Africa/Asmara", "ES": "Europe/Madrid", "ET": "Africa/Addis_Ababa", "FI": "Europe/Helsinki", "FJ": "Pacific/Fiji", "FK": "Atlantic/Stanley", "FM": "Pacific/Pohnpei", "FO": "Atlantic/Faroe", "FR": "Europe/Paris", "GA": "Africa/Libreville", "GB": "Europe/London", "GD": "America/Grenada", "GE": "Asia/Tbilisi", "GF": "America/Cayenne", "GG": "Europe/Guernsey", "GH": "Africa/Accra", "GI": "Europe/Gibraltar", "GL": "America/Godthab", "GM": "Africa/Banjul", "GN": "Africa/Conakry", "GP": "America/Guadeloupe", "GQ": "Africa/Malabo", "GR": "Europe/Athens", "GS": "Atlantic/South_Georgia", "GT": "America/Guatemala", "GU": "Pacific/Guam", "GW": "Africa/Bissau", "GY": "America/Guyana", "HK": "Asia/Hong_Kong", "HN": "America/Tegucigalpa", "HR": "Europe/Zagreb", "HT": "America/Port-au-Prince", "HU": "Europe/Budapest", "ID": "Asia/Jakarta", "IE": "Europe/Dublin", "IL": "Asia/Jerusalem", "IM": "Europe/Isle_of_Man", "IN": "Asia/Kolkata", "IO": "Indian/Chagos", "IQ": "Asia/Baghdad", "IR": "Asia/Tehran", "IS": "Atlantic/Reykjavik", "IT": "Europe/Rome", "JE": "Europe/Jersey", "JM": "America/Jamaica", "JO": "Asia/Amman", "JP": "Asia/Tokyo", "KE": "Africa/Nairobi", "KG": "Asia/Bishkek", "KH": "Asia/Phnom_Penh", "KI": "Pacific/Tarawa", "KM": "Indian/Comoro", "KN": "America/St_Kitts", "KP": "Asia/Pyongyang", "KR": "Asia/Seoul", "KW": "Asia/Kuwait", "KY": "America/Cayman", "KZ": "Asia/Almaty", "LA": "Asia/Vientiane", "LB": "Asia/Beirut", "LC": "America/St_Lucia", "LI": "Europe/Vaduz", "LK": "Asia/Colombo", "LR": "Africa/Monrovia", "LS": "Africa/Maseru", "LT": "Europe/Vilnius", "LU": "Europe/Luxembourg", "LV": "Europe/Riga", "LY": "Africa/Tripoli", "MA": "Africa/Casablanca", "MC": "Europe/Monaco", "MD": "Europe/Chisinau", "ME": "Europe/Podgorica", "MF": "America/Marigot", "MG": "Indian/Antananarivo", "MH": "Pacific/Majuro", "MK": "Europe/Skopje", "ML": "Africa/Bamako", "MM": "Asia/Rangoon", "MN": "Asia/Ulaanbaatar", "MO": "Asia/Macau", "MP": "Pacific/Saipan", "MQ": "America/Martinique", "MR": "Africa/Nouakchott", "MS": "America/Montserrat", "MT": "Europe/Malta", "MU": "Indian/Mauritius", "MV": "Indian/Maldives", "MW": "Africa/Blantyre", "MX": "America/Mexico_City", "MY": "Asia/Kuala_Lumpur", "MZ": "Africa/Maputo", "NA": "Africa/Windhoek", "NC": "Pacific/Noumea", "NE": "Africa/Niamey", "NF": "Pacific/Norfolk", "NG": "Africa/Lagos", "NI": "America/Managua", "NL": "Europe/Amsterdam", "NO": "Europe/Oslo", "NP": "Asia/Kathmandu", "NR": "Pacific/Nauru", "NU": "Pacific/Niue", "NZ": "Pacific/Auckland", "OM": "Asia/Muscat", "PA": "America/Panama", "PE": "America/Lima", "PF": "Pacific/Tahiti", "PG": "Pacific/Port_Moresby", "PH": "Asia/Manila", "PK": "Asia/Karachi", "PL": "Europe/Warsaw", "PM": "America/Miquelon", "PN": "Pacific/Pitcairn", "PR": "America/Puerto_Rico", "PS": "Asia/Gaza", "PT": "Europe/Lisbon", "PW": "Pacific/Palau", "PY": "America/Asuncion", "QA": "Asia/Qatar", "RE": "Indian/Reunion", "RO": "Europe/Bucharest", "RS": "Europe/Belgrade", "RU": "Europe/Moscow", "RW": "Africa/Kigali", "SA": "Asia/Riyadh", "SB": "Pacific/Guadalcanal", "SC": "Indian/Mahe", "SD": "Africa/Khartoum", "SE": "Europe/Stockholm", "SG": "Asia/Singapore", "SH": "Atlantic/St_Helena", "SI": "Europe/Ljubljana", "SJ": "Arctic/Longyearbyen", "SK": "Europe/Bratislava", "SL": "Africa/Freetown", "SM": "Europe/San_Marino", "SN": "Africa/Dakar", "SO": "Africa/Mogadishu", "SR": "America/Paramaribo", "SS": "Africa/Juba", "ST": "Africa/Sao_Tome", "SV": "America/El_Salvador", "SX": "America/Lower_Princes", "SY": "Asia/Damascus", "SZ": "Africa/Mbabane", "TC": "America/Grand_Turk", "TD": "Africa/Ndjamena", "TF": "Indian/Kerguelen", "TG": "Africa/Lome", "TH": "Asia/Bangkok", "TJ": "Asia/Dushanbe", "TK": "Pacific/Fakaofo", "TL": "Asia/Dili", "TM": "Asia/Ashgabat", "TN": "Africa/Tunis", "TO": "Pacific/Tongatapu", "TR": "Europe/Istanbul", "TT": "America/Port_of_Spain", "TV": "Pacific/Funafuti", "TW": "Asia/Taipei", "TZ": "Africa/Dar_es_Salaam", "UA": "Europe/Kiev", "UG": "Africa/Kampala", "US": "America/New_York", "UY": "America/Montevideo", "UZ": "Asia/Tashkent", "VA": "Europe/Vatican", "VC": "America/St_Vincent", "VE": "America/Caracas", "VG": "America/Tortola", "VI": "America/St_Thomas", "VN": "Asia/Ho_Chi_Minh", "VU": "Pacific/Efate", "WF": "Pacific/Wallis", "WS": "Pacific/Apia", "XK": "Europe/Belgrade", "YE": "Asia/Aden", "YT": "Indian/Mayotte", "ZA": "Africa/Johannesburg", "ZM": "Africa/Lusaka", "ZW": "Africa/Harare"
}

ENDPOINTS = [
    "https://de1.api.radio-browser.info/json/stations/search",
    "https://at1.api.radio-browser.info/json/stations/search",
    "https://nl1.api.radio-browser.info/json/stations/search",
]


def resolve_timezone(station: dict[str, Any]) -> str:
    """Resolve a station's timezone from metadata, coordinates, or country.

    Args:
        station: Station dictionary.

    Returns:
        Resolved IANA timezone string.
    """
    tz = (station.get("timezone") or "").strip()
    if tz and tz in pytz.all_timezones_set:
        return tz
    lat = station.get("geo_lat")
    lon = station.get("geo_long")
    if lat is not None and lon is not None:
        guess = _tzf.timezone_at(lat=lat, lng=lon)
        if guess and guess in pytz.all_timezones_set:
            return guess
    cc = (station.get("countrycode") or "").upper()
    return COUNTRY_TIMEZONES.get(cc, "UTC")


def fetch_stations() -> list[dict[str, Any]]:
    """Fetch stations from radio-browser with endpoint failover.

    Returns:
        List of normalized station dictionaries.

    Raises:
        RuntimeError: If all endpoints fail.
    """
    last_error = None
    payload = None
    for ep in ENDPOINTS:
        try:
            response = requests.get(ep, params={"limit": 100000, "lastcheckok": 1, "hidebroken": "true"}, timeout=60)
            response.raise_for_status()
            payload = response.json()
            logger.info("station fetch succeeded", extra={"endpoint": ep, "count": len(payload)})
            break
        except Exception as exc:
            last_error = exc
            logger.warning("station fetch failed", extra={"endpoint": ep, "error": str(exc)})
    if payload is None:
        raise RuntimeError(f"Could not fetch stations from any endpoint: {last_error}")

    normalized: list[dict[str, Any]] = []
    filtered = 0
    for s in payload:
        url = (s.get("url_resolved") or "").strip()
        votes = int(s.get("votes") or 0)
        if not url or votes < config.MIN_STATION_VOTES:
            filtered += 1
            continue
        item = {
            "stationuuid": str(s.get("stationuuid", "")),
            "name": str(s.get("name") or "Unknown"),
            "url_resolved": url,
            "country": str(s.get("country") or ""),
            "countrycode": str(s.get("countrycode") or "").upper(),
            "language": str(s.get("language") or ""),
            "timezone": str(s.get("timezone") or ""),
            "geo_lat": float(s.get("geo_lat")) if s.get("geo_lat") not in (None, "") else None,
            "geo_long": float(s.get("geo_long")) if s.get("geo_long") not in (None, "") else None,
            "votes": votes,
            "bitrate": int(s.get("bitrate") or 0),
            "codec": str(s.get("codec") or ""),
            "homepage": str(s.get("homepage") or ""),
            "favicon": str(s.get("favicon") or ""),
            "tags": str(s.get("tags") or ""),
            "timezone_resolved": "",
            "is_dead": False,
            "consecutive_failures": 0,
            "last_captured": None,
        }
        normalized.append(item)
    logger.info("station fetch normalized", extra={"total_fetched": len(payload), "filtered_out": filtered, "final_count": len(normalized)})
    return normalized


def refresh_station_cache() -> None:
    """Refresh station cache and summary files on disk."""
    Path("data").mkdir(parents=True, exist_ok=True)
    stations = fetch_stations()
    for s in stations:
        s["timezone_resolved"] = resolve_timezone(s)

    country_counts = Counter(s.get("countrycode") or "XX" for s in stations)
    language_counts = Counter((s.get("language") or "unknown").split(",")[0].strip() for s in stations)
    codec_counts = Counter(s.get("codec") or "unknown" for s in stations)

    Path("data/stations_cache.json").write_text(json.dumps(stations, ensure_ascii=False), encoding="utf-8")
    summary = {
        "total_count": len(stations),
        "count_per_country": dict(country_counts),
        "count_per_language": dict(language_counts),
        "count_per_codec": dict(codec_counts),
        "last_refresh": datetime.utcnow().isoformat(),
    }
    Path("data/stations_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    logger.info("station cache refreshed", extra={"count": len(stations)})


def load_station_cache() -> list[dict[str, Any]]:
    """Load cached stations, refreshing when stale.

    Returns:
        Cached station list.
    """
    cache_file = Path("data/stations_cache.json")
    stale = True
    if cache_file.exists():
        mtime = datetime.utcfromtimestamp(cache_file.stat().st_mtime)
        stale = datetime.utcnow() - mtime > timedelta(hours=config.STATION_REFRESH_INTERVAL_HOURS)
    if not cache_file.exists() or stale:
        refresh_station_cache()
    return json.loads(cache_file.read_text(encoding="utf-8"))
