"""Daily global digest generation logic."""
from __future__ import annotations

import asyncio
import json
from datetime import datetime, date
from pathlib import Path
from typing import Any

from anthropic import Anthropic
from sqlalchemy import select

from config import config
from database.db import get_session, save_daily_digest
from database.models import StationSummary
from utils.logger import get_logger

logger = get_logger(__name__)
client = Anthropic(api_key=config.ANTHROPIC_API_KEY)

REGIONS = {
    "north_america": ["US", "CA", "MX", "GL", "PM", "BM"],
    "latin_america": ["BR", "AR", "CL", "CO", "PE", "VE", "EC", "BO", "PY", "UY", "GY", "SR", "GF", "CU", "DO", "HT", "JM", "TT", "BB", "LC", "VC", "GD", "AG", "DM", "KN", "BS", "TC", "KY", "AW", "CW", "SX", "BQ", "MQ", "GP", "BL", "MF", "VG", "VI", "PR", "AI", "MS", "HN", "GT", "SV", "NI", "CR", "PA", "BZ"],
    "europe": ["GB", "DE", "FR", "IT", "ES", "PT", "NL", "BE", "LU", "CH", "AT", "SE", "NO", "DK", "FI", "IS", "IE", "PL", "CZ", "SK", "HU", "RO", "BG", "GR", "HR", "SI", "RS", "BA", "ME", "MK", "AL", "XK", "MD", "UA", "BY", "LT", "LV", "EE", "MT", "CY", "AD", "MC", "SM", "VA", "LI", "GI", "FO", "SJ", "AX", "GG", "JE", "IM"],
    "middle_east_north_africa": ["TR", "IL", "PS", "JO", "LB", "SY", "IQ", "IR", "SA", "AE", "QA", "KW", "BH", "OM", "YE", "EG", "LY", "TN", "DZ", "MA", "SD", "PK", "AF"],
    "sub_saharan_africa": ["NG", "ZA", "KE", "GH", "ET", "TZ", "UG", "CM", "CI", "SN", "MZ", "ZM", "ZW", "RW", "ML", "BF", "NE", "TD", "SL", "LR", "GN", "GW", "CV", "MR", "GM", "TG", "BJ", "GA", "CG", "CD", "CF", "SS", "ER", "DJ", "SO", "MG", "MU", "SC", "KM", "ST", "AO", "BW", "LS", "SZ", "NA", "MW", "BI", "GQ", "SH", "YT", "RE", "TF"],
    "south_asia": ["IN", "BD", "LK", "NP", "BT", "MV"],
    "east_southeast_asia": ["CN", "JP", "KR", "TW", "HK", "MO", "MN", "KP", "VN", "TH", "MY", "SG", "ID", "PH", "MM", "KH", "LA", "BN", "TL"],
    "central_asia": ["KZ", "UZ", "TM", "KG", "TJ", "AZ", "GE", "AM"],
    "oceania": ["AU", "NZ", "PG", "FJ", "SB", "VU", "WS", "TO", "KI", "FM", "MH", "PW", "NR", "TV", "CK", "NU", "TK", "WF", "PF", "NC", "GU", "MP", "AS", "NF", "CX", "CC"],
}

PROMPT = "You are the editor-in-chief of a global intelligence briefing read by senior decision-makers. Return ONLY valid JSON as instructed."


async def generate_daily_digest(date: str) -> dict[str, Any]:
    """Generate and persist a global digest for a given date.

    Args:
        date: Digest date in YYYY-MM-DD.

    Returns:
        Digest dictionary.
    """
    started = datetime.utcnow()
    d = datetime.fromisoformat(date).date()
    async with get_session() as s:
        q = select(StationSummary).where(StationSummary.summary_date == d, StationSummary.has_news.is_(True))
        rows = (await s.execute(q)).scalars().all()
    lines = []
    langs: set[str] = set()
    countries: set[str] = set()
    for r in rows:
        heads = json.loads(r.headlines_json or "[]")
        cats = sorted({h.get("category", "other") for h in heads})
        lines.append(f"[{r.station_uuid[:2]}] [{r.station_uuid}]: {r.top_story or 'N/A'} | Categories: {','.join(cats)} | Headlines: {len(heads)}")
        if r.language_detected:
            langs.add(r.language_detected)
    chunks = [lines[i:i + 200] for i in range(0, len(lines), 200)] or [[]]
    merged = []
    for chunk in chunks:
        content = "\n".join(chunk)
        resp = await asyncio.to_thread(client.messages.create, model="claude-sonnet-4-20250514", max_tokens=3000, temperature=0, system=PROMPT, messages=[{"role": "user", "content": content}])
        text = "".join(getattr(block, "text", "") for block in resp.content)
        try:
            merged.append(json.loads(text))
        except Exception:
            pass
    digest = merged[0] if merged else {}
    digest.setdefault("digest_date", date)
    digest.setdefault("total_stations_monitored", len(rows))
    digest.setdefault("total_stations_with_news", len(rows))
    digest.setdefault("languages_processed", sorted(langs))
    digest.setdefault("countries_covered", sorted(countries))
    digest.setdefault("global_stories", [])
    digest.setdefault("regional_digests", {k: {"stations_monitored": 0, "top_stories": [], "notable_local": []} for k in REGIONS})
    digest.setdefault("statistics", {"global_story_count": len(digest.get("global_stories", []))})
    digest.setdefault("emergency_alerts", [])
    digest["digest_generated_at"] = datetime.utcnow().isoformat()

    Path("data/digests").mkdir(parents=True, exist_ok=True)
    await save_daily_digest(digest)
    logger.info("daily digest generated", extra={"duration_seconds": (datetime.utcnow() - started).total_seconds(), "stations": len(rows), "global_stories": len(digest.get("global_stories", []))})
    return digest
