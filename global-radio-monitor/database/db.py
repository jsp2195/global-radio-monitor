"""Async database helpers and persistence API."""
from __future__ import annotations

import json
from contextlib import asynccontextmanager
from datetime import date, datetime
from pathlib import Path
from typing import Any, AsyncIterator

from sqlalchemy import delete, func, select
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from config import config
from database.models import Base, DailyDigest, Station, StationSummary, Transcript

engine = create_async_engine(config.DB_URL, future=True)
SessionLocal = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


@asynccontextmanager
async def get_session() -> AsyncIterator[AsyncSession]:
    """Provide an async transactional session context.

    Returns:
        Async SQLAlchemy session iterator.
    """
    async with SessionLocal() as session:
        yield session


async def init_db() -> None:
    """Create directories and initialize all database tables."""
    Path("data/digests").mkdir(parents=True, exist_ok=True)
    Path("data/logs").mkdir(parents=True, exist_ok=True)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def save_transcript(transcript_data: dict[str, Any]) -> int:
    """Persist a transcript row.

    Args:
        transcript_data: Transcript payload.

    Returns:
        Inserted transcript ID.
    """
    async with get_session() as s:
        row = Transcript(**transcript_data)
        s.add(row)
        await s.commit()
        await s.refresh(row)
        return row.id


async def save_station_summary(summary_data: dict[str, Any]) -> int:
    """Insert or replace a daily station summary.

    Args:
        summary_data: Summary payload dictionary.

    Returns:
        Summary row ID.
    """
    async with get_session() as s:
        stmt = insert(StationSummary).values(**summary_data)
        stmt = stmt.on_conflict_do_update(
            index_elements=["station_uuid", "summary_date"],
            set_=summary_data,
        )
        await s.execute(stmt)
        await s.commit()
        query = select(StationSummary.id).where(
            StationSummary.station_uuid == summary_data["station_uuid"],
            StationSummary.summary_date == summary_data["summary_date"],
        )
        result = await s.execute(query)
        return int(result.scalar_one())


async def save_daily_digest(digest_data: dict[str, Any]) -> None:
    """Persist daily digest and write JSON artifact.

    Args:
        digest_data: Full digest object.
    """
    digest_date = date.fromisoformat(digest_data["digest_date"])
    out_path = Path("data/digests") / f"{digest_data['digest_date']}.json"
    out_path.write_text(json.dumps(digest_data, ensure_ascii=False, indent=2), encoding="utf-8")
    row = {
        "digest_date": digest_date,
        "digest_json": json.dumps(digest_data, ensure_ascii=False),
        "generated_at": datetime.utcnow(),
        "stations_monitored": digest_data.get("total_stations_monitored", 0),
        "stations_with_news": digest_data.get("total_stations_with_news", 0),
        "global_story_count": len(digest_data.get("global_stories", [])),
        "emergency_alert_count": len(digest_data.get("emergency_alerts", [])),
    }
    async with get_session() as s:
        stmt = insert(DailyDigest).values(**row)
        stmt = stmt.on_conflict_do_update(index_elements=["digest_date"], set_=row)
        await s.execute(stmt)
        await s.commit()


async def get_digest(date_str: str) -> dict[str, Any] | None:
    """Load a digest by date.

    Args:
        date_str: YYYY-MM-DD date string.

    Returns:
        Parsed digest dict or None.
    """
    async with get_session() as s:
        q = select(DailyDigest).where(DailyDigest.digest_date == date.fromisoformat(date_str))
        r = (await s.execute(q)).scalar_one_or_none()
        return json.loads(r.digest_json) if r else None


async def get_latest_digest_date() -> str | None:
    """Return most recent digest date string."""
    async with get_session() as s:
        q = select(func.max(DailyDigest.digest_date))
        value = (await s.execute(q)).scalar_one_or_none()
        return value.isoformat() if value else None


async def get_station_history(uuid: str, limit: int = 30) -> list[dict[str, Any]]:
    """Fetch station recent summaries for dashboard display."""
    async with get_session() as s:
        q = (
            select(StationSummary)
            .where(StationSummary.station_uuid == uuid)
            .order_by(StationSummary.summary_date.desc())
            .limit(limit)
        )
        rows = (await s.execute(q)).scalars().all()
        return [
            {
                "summary_date": r.summary_date.isoformat(),
                "top_story": r.top_story,
                "has_news": r.has_news,
                "headlines": json.loads(r.headlines_json or "[]"),
                "news_density": r.news_density or 0,
            }
            for r in rows
        ]


async def get_today_stats(date_str: str) -> dict[str, int]:
    """Get aggregate counters for one day."""
    d = date.fromisoformat(date_str)
    async with get_session() as s:
        total = (await s.execute(select(func.count()).select_from(StationSummary).where(StationSummary.summary_date == d))).scalar_one()
        news = (await s.execute(select(func.count()).select_from(StationSummary).where(StationSummary.summary_date == d, StationSummary.has_news.is_(True)))).scalar_one()
        emergency = (await s.execute(select(func.count()).select_from(StationSummary).where(StationSummary.summary_date == d, StationSummary.emergency_alerts.is_(True)))).scalar_one()
        return {"processed": int(total), "news": int(news), "emergency": int(emergency)}


async def update_station_failure(uuid: str) -> None:
    """Increment failure counter for station and update dead state."""
    async with get_session() as s:
        st = await s.get(Station, uuid)
        if st is None:
            return
        st.consecutive_failures += 1
        if st.consecutive_failures >= 3:
            st.is_dead = True
        await s.commit()


async def reset_station_failures(uuid: str) -> None:
    """Reset station failure counter after success."""
    async with get_session() as s:
        st = await s.get(Station, uuid)
        if st is None:
            return
        st.consecutive_failures = 0
        st.is_dead = False
        st.last_captured = datetime.utcnow()
        await s.commit()


async def mark_station_dead(uuid: str) -> None:
    """Mark station as dead."""
    async with get_session() as s:
        st = await s.get(Station, uuid)
        if st:
            st.is_dead = True
            await s.commit()


async def upsert_station(station_data: dict[str, Any]) -> None:
    """Insert or update station metadata."""
    row = {
        "uuid": station_data["stationuuid"],
        "name": station_data["name"],
        "country": station_data.get("country"),
        "countrycode": station_data.get("countrycode"),
        "language": station_data.get("language"),
        "timezone_resolved": station_data.get("timezone_resolved"),
        "stream_url": station_data.get("url_resolved"),
        "votes": station_data.get("votes", 0),
        "bitrate": station_data.get("bitrate", 0),
        "codec": station_data.get("codec"),
        "homepage": station_data.get("homepage"),
        "tags": station_data.get("tags"),
        "is_dead": station_data.get("is_dead", False),
        "consecutive_failures": station_data.get("consecutive_failures", 0),
        "last_seen": datetime.utcnow(),
    }
    async with get_session() as s:
        stmt = insert(Station).values(**row)
        stmt = stmt.on_conflict_do_update(index_elements=["uuid"], set_=row)
        await s.execute(stmt)
        await s.commit()
