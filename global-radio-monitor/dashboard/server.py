"""FastAPI dashboard and API server."""
from __future__ import annotations

import json
import secrets
from datetime import datetime
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from fastapi.templating import Jinja2Templates
from sqlalchemy import desc, select

from config import config
from database.db import get_digest, get_latest_digest_date, get_session, get_station_history
from database.models import Station, StationSummary, Transcript

app = FastAPI(title="Global Radio Monitor")
security = HTTPBasic(auto_error=False)
templates = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))
worker_pool: Any = None
start_time = datetime.utcnow()


def set_worker_pool(pool: Any) -> None:
    """Attach runtime worker pool for status APIs."""
    global worker_pool
    worker_pool = pool


def require_auth(credentials: HTTPBasicCredentials | None = Depends(security)) -> str:
    """Validate HTTP Basic credentials for protected routes."""
    if not credentials:
        raise HTTPException(status_code=401, headers={"WWW-Authenticate": "Basic"})
    user_ok = secrets.compare_digest(credentials.username, config.DASHBOARD_USERNAME)
    pass_ok = secrets.compare_digest(credentials.password, config.DASHBOARD_PASSWORD)
    if not (user_ok and pass_ok):
        raise HTTPException(status_code=401, headers={"WWW-Authenticate": "Basic"})
    return credentials.username


@app.get("/")
async def home(_: str = Depends(require_auth)) -> RedirectResponse:
    """Redirect root to latest digest page."""
    return RedirectResponse(url="/digest/latest")


@app.get("/digest/latest")
async def digest_latest(_: str = Depends(require_auth)) -> RedirectResponse:
    """Redirect to latest available digest date."""
    latest = await get_latest_digest_date()
    if not latest:
        latest = datetime.utcnow().date().isoformat()
    return RedirectResponse(url=f"/digest/{latest}")


@app.get("/digest/{date}")
async def digest_page(request: Request, date: str, _: str = Depends(require_auth)):
    """Render digest page for selected date."""
    digest = await get_digest(date)
    if not digest:
        return templates.TemplateResponse("index.html", {"request": request, "processing": True, "date": date, "status": worker_pool.get_status() if worker_pool else {}})
    latest = await get_latest_digest_date()
    return templates.TemplateResponse("index.html", {"request": request, "digest": digest, "date": date, "latest": latest, "processing": False})


@app.get("/station/{uuid}")
async def station_page(request: Request, uuid: str, _: str = Depends(require_auth)):
    """Render station detail page."""
    async with get_session() as s:
        station = await s.get(Station, uuid)
        q = select(Transcript).where(Transcript.station_uuid == uuid).order_by(desc(Transcript.captured_at)).limit(1)
        transcript = (await s.execute(q)).scalar_one_or_none()
    history = await get_station_history(uuid, limit=7)
    today = history[0] if history else {"headlines": [], "news_density": 0, "top_story": None}
    return templates.TemplateResponse("station.html", {"request": request, "station": station, "history": history, "today": today, "transcript": transcript})


@app.get("/status")
async def status_page(request: Request, _: str = Depends(require_auth)):
    """Render live system status page."""
    return templates.TemplateResponse("status.html", {"request": request, "status": worker_pool.get_status() if worker_pool else {}})


@app.get("/api/digest/{date}")
async def digest_api(date: str, _: str = Depends(require_auth)) -> JSONResponse:
    """Return raw digest JSON."""
    digest = await get_digest(date)
    return JSONResponse(content=digest or {})


@app.get("/api/status")
async def status_api(_: str = Depends(require_auth)) -> JSONResponse:
    """Return worker status metrics."""
    return JSONResponse(content=worker_pool.get_status() if worker_pool else {})


@app.get("/api/stations")
async def stations_api(
    page: int = Query(1, ge=1),
    per_page: int = Query(50, ge=1, le=500),
    country: str | None = None,
    has_news_today: bool | None = None,
    _: str = Depends(require_auth),
) -> JSONResponse:
    """Return paginated stations list with optional filters."""
    async with get_session() as s:
        q = select(Station)
        if country:
            q = q.where(Station.countrycode == country.upper())
        rows = (await s.execute(q.offset((page - 1) * per_page).limit(per_page))).scalars().all()
        payload = [{"uuid": r.uuid, "name": r.name, "country": r.country, "countrycode": r.countrycode, "is_dead": r.is_dead, "last_captured": r.last_captured.isoformat() if r.last_captured else None} for r in rows]
        if has_news_today is not None:
            today = datetime.utcnow().date()
            uuids = {u for (u,) in (await s.execute(select(StationSummary.station_uuid).where(StationSummary.summary_date == today, StationSummary.has_news.is_(has_news_today)))).all()}
            payload = [p for p in payload if p["uuid"] in uuids]
    return JSONResponse(content={"page": page, "per_page": per_page, "stations": payload})


@app.get("/api/station/{uuid}")
async def station_api(uuid: str, _: str = Depends(require_auth)) -> JSONResponse:
    """Return station details and summary history."""
    async with get_session() as s:
        station = await s.get(Station, uuid)
    history = await get_station_history(uuid, limit=30)
    return JSONResponse(content={"station": {"uuid": station.uuid, "name": station.name, "country": station.country, "countrycode": station.countrycode} if station else None, "history": history})


@app.get("/api/headlines/{date}")
async def headlines_api(
    date: str,
    sort_by: str = Query("stations_reporting"),
    region: str | None = None,
    category: str | None = None,
    significance: str | None = None,
    _: str = Depends(require_auth),
) -> JSONResponse:
    """Return flattened headlines with filtering and sorting."""
    async with get_session() as s:
        rows = (await s.execute(select(StationSummary).where(StationSummary.summary_date == datetime.fromisoformat(date).date()))).scalars().all()
    out = []
    for r in rows:
        for h in json.loads(r.headlines_json or "[]"):
            h["station_uuid"] = r.station_uuid
            out.append(h)
    if category:
        out = [x for x in out if x.get("category") == category]
    if significance:
        out = [x for x in out if x.get("significance") == significance]
    out.sort(key=lambda x: x.get(sort_by, 0), reverse=True)
    return JSONResponse(content={"headlines": out, "region": region})


@app.get("/health")
async def health() -> JSONResponse:
    """Return unauthenticated health status."""
    uptime = (datetime.utcnow() - start_time).total_seconds()
    return JSONResponse(content={"status": "ok", "uptime": uptime})
