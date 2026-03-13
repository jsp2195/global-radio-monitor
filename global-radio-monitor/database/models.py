"""Database ORM models."""
from __future__ import annotations

from datetime import date, datetime
from sqlalchemy import Boolean, Date, DateTime, Float, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    """Declarative SQLAlchemy base class."""


class Station(Base):
    """Registered station metadata and health."""

    __tablename__ = "stations"

    uuid: Mapped[str] = mapped_column(String, primary_key=True)
    name: Mapped[str] = mapped_column(String, nullable=False)
    country: Mapped[str | None] = mapped_column(String)
    countrycode: Mapped[str | None] = mapped_column(String(2), index=True)
    language: Mapped[str | None] = mapped_column(String)
    timezone_resolved: Mapped[str | None] = mapped_column(String)
    stream_url: Mapped[str | None] = mapped_column(Text)
    votes: Mapped[int] = mapped_column(Integer, default=0)
    bitrate: Mapped[int] = mapped_column(Integer, default=0)
    codec: Mapped[str | None] = mapped_column(String)
    homepage: Mapped[str | None] = mapped_column(String)
    tags: Mapped[str | None] = mapped_column(String)
    is_dead: Mapped[bool] = mapped_column(Boolean, default=False)
    consecutive_failures: Mapped[int] = mapped_column(Integer, default=0)
    last_captured: Mapped[datetime | None] = mapped_column(DateTime)
    last_seen: Mapped[datetime | None] = mapped_column(DateTime)


class Transcript(Base):
    """Captured transcript records."""

    __tablename__ = "transcripts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    station_uuid: Mapped[str] = mapped_column(String, ForeignKey("stations.uuid"), index=True)
    captured_date: Mapped[date] = mapped_column(Date, index=True)
    captured_at: Mapped[datetime] = mapped_column(DateTime)
    language_detected: Mapped[str | None] = mapped_column(String)
    language_confidence: Mapped[float | None] = mapped_column(Float)
    word_count: Mapped[int | None] = mapped_column(Integer)
    speech_ratio: Mapped[float | None] = mapped_column(Float)
    segment_count: Mapped[int | None] = mapped_column(Integer)
    duration_seconds: Mapped[float | None] = mapped_column(Float)
    full_text: Mapped[str | None] = mapped_column(Text)

    __table_args__ = (Index("ix_transcript_station_date", "station_uuid", "captured_date"),)


class StationSummary(Base):
    """Per-station daily extracted news summary."""

    __tablename__ = "station_summaries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    station_uuid: Mapped[str] = mapped_column(String, ForeignKey("stations.uuid"), index=True)
    summary_date: Mapped[date] = mapped_column(Date, index=True)
    has_news: Mapped[bool] = mapped_column(Boolean)
    top_story: Mapped[str | None] = mapped_column(Text)
    headlines_json: Mapped[str | None] = mapped_column(Text)
    news_density: Mapped[float | None] = mapped_column(Float)
    emergency_alerts: Mapped[bool] = mapped_column(Boolean, default=False)
    emergency_description: Mapped[str | None] = mapped_column(Text)
    transcript_quality: Mapped[str | None] = mapped_column(String)
    language_detected: Mapped[str | None] = mapped_column(String)
    processed_at: Mapped[datetime | None] = mapped_column(DateTime)

    __table_args__ = (
        UniqueConstraint("station_uuid", "summary_date", name="uq_station_summary_date"),
        Index("ix_summary_date_has_news", "summary_date", "has_news"),
    )


class DailyDigest(Base):
    """Daily global digest storage."""

    __tablename__ = "daily_digests"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    digest_date: Mapped[date] = mapped_column(Date, unique=True, index=True)
    digest_json: Mapped[str] = mapped_column(Text)
    generated_at: Mapped[datetime] = mapped_column(DateTime)
    stations_monitored: Mapped[int] = mapped_column(Integer)
    stations_with_news: Mapped[int] = mapped_column(Integer)
    global_story_count: Mapped[int] = mapped_column(Integer)
    emergency_alert_count: Mapped[int] = mapped_column(Integer, default=0)
