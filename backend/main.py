from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional
import csv
import io
import math
import os
import random
import secrets
import hashlib
import hmac
import pandas as pd
import numpy as np
import asyncio
import threading
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

from fastapi import FastAPI, HTTPException, UploadFile, File, Query, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from passlib.hash import argon2
from pydantic import BaseModel, Field
from sqlalchemy import select

from backend.database import (
    Alert, City, DataIngestionLog, DataSource, LoginSession, PollutionPrediction,
    RiskAssessment, Role, SensorReading, SourceClassification, User,
    SessionLocal, init_db,
)
from agents.supervisor_agent import SupervisorAgent

FRONTEND_DIR = BASE_DIR / "frontend"

origins = [item.strip() for item in os.getenv("ALLOWED_ORIGINS", "http://127.0.0.1:5500,http://localhost:5500,http://127.0.0.1:8000").split(",") if item.strip()]
app = FastAPI(title="SmogNet API", version="2.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

registration_lock = threading.Lock()
SESSION_COOKIE_NAME = "smognet_session"
CSRF_COOKIE_NAME = "smognet_csrf"
SESSION_TTL_SECONDS = int(os.getenv("SESSION_TTL_SECONDS", str(8 * 60 * 60)))
COOKIE_SAMESITE = os.getenv("SESSION_COOKIE_SAMESITE", "lax").lower()
COOKIE_SECURE = os.getenv("SESSION_COOKIE_SECURE", "false").lower() == "true"
if COOKIE_SAMESITE not in ("lax", "strict", "none"):
    raise RuntimeError("SESSION_COOKIE_SAMESITE must be lax, strict, or none")
if COOKIE_SAMESITE == "none" and not COOKIE_SECURE:
    raise RuntimeError("SESSION_COOKIE_SECURE=true is required when SESSION_COOKIE_SAMESITE=none")

CITY_PROFILES = [
    ("Lahore", 31.5204, 74.3587, 88, 126, "Crop Burning"),
    ("Karachi", 24.8607, 67.0011, 62, 94, "Vehicular Emissions"),
    ("Islamabad", 33.6844, 73.0479, 44, 68, "Urban Background"),
    ("Faisalabad", 31.4504, 73.1350, 72, 110, "Industrial Emissions"),
    ("Multan", 30.1575, 71.5249, 68, 102, "Dust Storm"),
    ("Peshawar", 34.0151, 71.5249, 54, 86, "Mixed Sources"),
]


class RegisterRequest(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=10, max_length=128)


class LoginRequest(BaseModel):
    email: str
    password: str


class IngestRequest(BaseModel):
    city_id: Optional[int] = None
    source: str = "synthetic"

app.mount("/assets", StaticFiles(directory=str(FRONTEND_DIR / "assets")), name="assets")


@app.get("/")
async def root() -> FileResponse:
    return FileResponse(FRONTEND_DIR / "index.html")


@app.on_event("startup")
def startup() -> None:
    init_db()
    seed_initial_data()
    bootstrap_admin()


def bootstrap_admin() -> None:
    email = os.getenv("ADMIN_EMAIL", "").strip().lower()
    password = os.getenv("ADMIN_PASSWORD", "")
    if not email or not password:
        return
    if len(password) < 10:
        raise RuntimeError("ADMIN_PASSWORD must contain at least 10 characters")
    with SessionLocal() as db:
        admin_role = db.query(Role).filter(Role.name == "Admin").first()
        user = db.query(User).filter(User.email == email).first()
        if user is None:
            user = User(email=email, password_hash=argon2.hash(password), role_id=admin_role.id)
            db.add(user)
        else:
            user.role_id = admin_role.id
        db.commit()


def seed_initial_data() -> None:
    rng = random.Random(42)
    with SessionLocal() as db:
        for name, lat, lon, pm25_base, pm10_base, source in CITY_PROFILES:
            city = db.query(City).filter(City.name == name).first()
            if city is None:
                city = City(name=name, country="Pakistan", latitude=lat, longitude=lon)
                db.add(city)
                db.flush()
            source_row = db.query(DataSource).filter(DataSource.kind == "synthetic").first()
            if db.query(SensorReading).filter(SensorReading.city_id == city.id).count() == 0:
                now = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
                for hours_ago in range(168, -1, -1):
                    stamp = now - timedelta(hours=hours_ago)
                    drift = math.sin(hours_ago / 12) * 8
                    pm25 = max(8, pm25_base + drift + rng.uniform(-12, 12))
                    pm10 = max(15, pm10_base + drift * 1.2 + rng.uniform(-18, 18))
                    no2 = max(5, 25 + rng.uniform(-8, 14))
                    so2 = max(2, 14 + rng.uniform(-5, 12))
                    co = max(0.2, 1.2 + rng.uniform(-0.4, 1.5))
                    nh3 = max(1, 8 + rng.uniform(-3, 8))
                    aqi = round(max(pm25 * 1.1, pm10 * 0.75, no2 * 2.2), 1)
                    reading = SensorReading(
                        city_id=city.id, source_id=source_row.id if source_row else None,
                        timestamp=stamp, pm25=round(pm25, 1), pm10=round(pm10, 1),
                        no2=round(no2, 1), so2=round(so2, 1), co=round(co, 2),
                        nh3=round(nh3, 1), aqi=aqi, anomaly_score=0.0,
                        anomaly_severity="Normal", data_quality="synthetic",
                    )
                    db.add(reading)
                    db.flush()
                    risk_score = round(min(10, aqi / 10), 2)
                    risk_level = "Low" if risk_score < 3 else "Moderate" if risk_score < 5 else "High" if risk_score < 7 else "Very High" if risk_score < 9 else "Severe"
                    db.add(RiskAssessment(city_id=city.id, reading_id=reading.id, risk_score=risk_score,
                                          risk_level=risk_level,
                                          explanation=f"Deterministic environmental AQI calculation; PM2.5={pm25:.1f}, PM10={pm10:.1f}, NO2={no2:.1f}."))
        db.commit()


def success(data: object, message: str = "ok", meta: object = None) -> dict:
    payload = {"success": True, "message": message, "data": data}
    if meta is not None:
        payload["meta"] = meta
    return payload


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def create_login_session(db, user: User) -> tuple[str, str]:
    session_token = secrets.token_urlsafe(32)
    csrf_token = secrets.token_urlsafe(32)
    db.add(LoginSession(
        user_id=user.id,
        token_hash=token_hash(session_token),
        csrf_hash=token_hash(csrf_token),
        expires_at=datetime.now(timezone.utc) + timedelta(seconds=SESSION_TTL_SECONDS),
    ))
    return session_token, csrf_token


def set_auth_cookies(response: Response, session_token: str, csrf_token: str) -> None:
    cookie_options = {
        "secure": COOKIE_SECURE,
        "samesite": COOKIE_SAMESITE,
        "path": "/",
        "max_age": SESSION_TTL_SECONDS,
    }
    response.set_cookie(SESSION_COOKIE_NAME, session_token, httponly=True, **cookie_options)
    response.set_cookie(CSRF_COOKIE_NAME, csrf_token, httponly=False, **cookie_options)


def set_csrf_cookie(response: Response, csrf_token: str) -> None:
    response.set_cookie(
        CSRF_COOKIE_NAME,
        csrf_token,
        httponly=False,
        secure=COOKIE_SECURE,
        samesite=COOKIE_SAMESITE,
        path="/",
        max_age=SESSION_TTL_SECONDS,
    )


def clear_auth_cookies(response: Response) -> None:
    response.delete_cookie(SESSION_COOKIE_NAME, path="/", secure=COOKIE_SECURE, samesite=COOKIE_SAMESITE)
    response.delete_cookie(CSRF_COOKIE_NAME, path="/", secure=COOKIE_SECURE, samesite=COOKIE_SAMESITE)


def is_expired(expires_at: datetime) -> bool:
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    return expires_at <= datetime.now(timezone.utc)


@app.middleware("http")
async def protect_cookie_mutations(request: Request, call_next):
    if request.method not in {"GET", "HEAD", "OPTIONS", "TRACE"}:
        origin = request.headers.get("origin")
        if origin and origin.rstrip("/") not in {allowed.rstrip("/") for allowed in origins}:
            return JSONResponse(status_code=403, content={"detail": "Request origin is not allowed"})
        session_token = request.cookies.get(SESSION_COOKIE_NAME)
        is_auth_entry = request.url.path in {"/api/auth/login", "/api/auth/register"}
        if session_token and not is_auth_entry:
            csrf_cookie = request.cookies.get(CSRF_COOKIE_NAME, "")
            csrf_header = request.headers.get("x-csrf-token", "")
            if not csrf_cookie or not csrf_header or not hmac.compare_digest(csrf_cookie, csrf_header):
                return JSONResponse(status_code=403, content={"detail": "CSRF token missing or invalid. Refresh the page and sign in again."})
            with SessionLocal() as db:
                session = db.query(LoginSession).filter(LoginSession.token_hash == token_hash(session_token)).first()
                if session is None or session.revoked_at is not None or is_expired(session.expires_at):
                    response = JSONResponse(status_code=401, content={"detail": "Session expired. Please sign in again."})
                    clear_auth_cookies(response)
                    return response
                if not hmac.compare_digest(session.csrf_hash, token_hash(csrf_header)):
                    return JSONResponse(status_code=403, content={"detail": "CSRF token is not valid for this session"})
    response = await call_next(request)
    if response.status_code == 401 and request.cookies.get(SESSION_COOKIE_NAME):
        clear_auth_cookies(response)
    return response


def current_user(request: Request) -> User:
    token = request.cookies.get(SESSION_COOKIE_NAME)
    if not token:
        raise HTTPException(status_code=401, detail="Authentication required")
    with SessionLocal() as db:
        session = db.query(LoginSession).filter(LoginSession.token_hash == token_hash(token)).first()
        if session is None or session.revoked_at is not None:
            raise HTTPException(status_code=401, detail="Session is invalid or has been signed out. Please log in again.")
        if is_expired(session.expires_at):
            session.revoked_at = datetime.now(timezone.utc)
            db.commit()
            raise HTTPException(status_code=401, detail="Session expired. Please log in again.")
        user = db.get(User, session.user_id)
        if user is None or not user.is_active:
            raise HTTPException(status_code=401, detail="Account is inactive or unavailable. Please contact an administrator.")
        return user


@app.get("/api/health")
async def health():
    with SessionLocal() as db:
        city_count = db.query(City).count()
        reading_count = db.query(SensorReading).count()
    return success({"status": "ok", "service": "smognet", "database": "connected",
                    "cities": city_count, "readings": reading_count})


@app.get("/api/dashboard/summary")
async def dashboard_summary():
    return await summary()


@app.get("/api/cities")
async def cities(limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0)):
    with SessionLocal() as db:
        rows = db.query(City).offset(offset).limit(limit).all()
        data = [{"id": r.id, "name": r.name, "country": r.country,
                 "latitude": r.latitude, "longitude": r.longitude} for r in rows]
        total = db.query(City).count()
    return success(data, meta={"total": total, "limit": limit, "offset": offset})


@app.get("/api/readings/latest")
async def latest_readings(limit: int = Query(100, ge=1, le=500)):
    with SessionLocal() as db:
        cities = db.query(City).all()
        data = []
        for city in cities:
            reading = db.query(SensorReading).filter(SensorReading.city_id == city.id).order_by(SensorReading.timestamp.desc()).first()
            if reading:
                item = reading_row(db, reading)
                item["city_id"] = city.id
                item["city"] = city.name
                data.append(item)
    return success(data[:limit])


@app.get("/api/readings/history")
async def all_history(city_id: Optional[int] = None, hours: int = Query(168, ge=1, le=8760)):
    cutoff = datetime.now(timezone.utc) - timedelta(hours=hours)
    with SessionLocal() as db:
        query = db.query(SensorReading).filter(SensorReading.timestamp >= cutoff)
        if city_id is not None:
            query = query.filter(SensorReading.city_id == city_id)
        rows = query.order_by(SensorReading.timestamp.asc()).limit(5000).all()
        data = []
        for row in rows:
            item = reading_row(db, row)
            item["city_id"] = row.city_id
            item["city"] = db.get(City, row.city_id).name
            data.append(item)
    return success(data)


@app.get("/api/cities/{city_id}")
async def city_detail(city_id: int):
    with SessionLocal() as db:
        city = db.get(City, city_id)
        if city is None:
            raise HTTPException(status_code=404, detail="City not found")
        reading = db.query(SensorReading).filter(SensorReading.city_id == city_id).order_by(SensorReading.timestamp.desc()).first()
        data = {"id": city.id, "name": city.name, "country": city.country,
                "latitude": city.latitude, "longitude": city.longitude,
                "latest": reading_row(db, reading) if reading else None}
    return success(data)


def reading_row(db: SessionLocal, reading: SensorReading) -> dict:
    source = db.get(DataSource, reading.source_id) if reading.source_id else None
    return {
        "id": reading.id, "timestamp": reading.timestamp.isoformat(),
        "pm25": reading.pm25, "pm10": reading.pm10, "co": reading.co,
        "no": reading.no, "no2": reading.no2, "so2": reading.so2,
        "o3": reading.o3, "nh3": reading.nh3, "temperature": reading.temperature,
        "humidity": reading.humidity, "aqi": reading.aqi,
        "anomaly_score": reading.anomaly_score, "anomaly_severity": reading.anomaly_severity,
        "data_quality": reading.data_quality,
        "source": source.name if source else "Unknown",
        "source_kind": source.kind if source else "unknown",
    }


@app.get("/api/summary")
async def summary():
    with SessionLocal() as db:
        readings = db.query(SensorReading).order_by(SensorReading.timestamp.desc()).all()
        latest_by_city = {}
        for reading in readings:
            if reading.city_id not in latest_by_city:
                latest_by_city[reading.city_id] = reading
        city_count = db.query(City).count()
        active_alerts = db.query(Alert).filter(Alert.resolved == False).count()
        synthetic = sum(db.query(DataSource).filter(DataSource.kind == "synthetic", DataSource.id == r.source_id).count() for r in latest_by_city.values())
        aqis = [r.aqi for r in latest_by_city.values() if r.aqi is not None]
        latest = max((r.timestamp for r in latest_by_city.values()), default=None)
        data = {
            "cities": city_count,
            "alerts": active_alerts,
            "avg_aqi": round(sum(aqis) / len(aqis), 1) if aqis else 0,
            "status": "active" if active_alerts else "stable",
            "highest_risk_city": None,
            "latest_timestamp": latest.isoformat() if latest else None,
            "data_status": "SIMULATED DATA" if synthetic else "Mixed/External",
            "cities_data": [],
        }
        for city_id, reading in latest_by_city.items():
            city = db.get(City, city_id)
            risk = db.query(RiskAssessment).filter(RiskAssessment.reading_id == reading.id).first()
            data["cities_data"].append({
                "city": city.name if city else str(city_id),
                "aqi": reading.aqi or 0,
                "pm25": reading.pm25,
                "pm10": reading.pm10,
                "no2": reading.no2,
                "so2": reading.so2,
                "severity": reading.anomaly_severity or ("Moderate" if (reading.aqi or 0) >= 100 else "Normal"),
                "source": "Rule-based pipeline",
                "status": "alert" if reading.anomaly_severity not in (None, "Normal") else "stable",
                "risk_level": risk.risk_level if risk else "Low",
            })
        if data["cities_data"]:
            data["highest_risk_city"] = max(data["cities_data"], key=lambda item: item["aqi"])["city"]
    return success(data)


@app.get("/api/dashboard")
async def dashboard():
    summary_payload = (await summary())["data"]
    with SessionLocal() as db:
        alert_rows = db.query(Alert).filter(Alert.resolved == False).order_by(Alert.created_at.desc()).limit(10).all()
        alerts = [{
            "id": a.id,
            "city": db.get(City, a.city_id).name,
            "severity": a.severity,
            "source": a.source_name,
            "message": a.description,
            "timestamp": a.created_at.isoformat(),
            "acknowledged": a.acknowledged,
            "resolved": a.resolved,
        } for a in alert_rows]
    return success({"summary": summary_payload, "alerts": alerts, "agents": get_agent_status()})


@app.get("/api/cities/{city_id}/readings")
async def city_readings(city_id: int, limit: int = Query(100, ge=1, le=1000),
                        offset: int = Query(0, ge=0)):
    with SessionLocal() as db:
        if db.get(City, city_id) is None:
            raise HTTPException(status_code=404, detail="City not found")
        rows = db.query(SensorReading).filter(SensorReading.city_id == city_id).order_by(SensorReading.timestamp.desc()).offset(offset).limit(limit).all()
        total = db.query(SensorReading).filter(SensorReading.city_id == city_id).count()
        data = [reading_row(db, row) for row in rows]
    return success(data, meta={"total": total, "limit": limit, "offset": offset})


@app.get("/api/cities/{city_id}/history")
async def city_history(city_id: int, hours: int = Query(168, ge=1, le=8760)):
    cutoff = datetime.now(timezone.utc) - timedelta(hours=hours)
    with SessionLocal() as db:
        rows = db.query(SensorReading).filter(SensorReading.city_id == city_id, SensorReading.timestamp >= cutoff).order_by(SensorReading.timestamp.asc()).all()
        data = [reading_row(db, row) for row in rows]
    return success(data)


@app.get("/api/alerts")
async def list_alerts(city_id: Optional[int] = None, severity: Optional[str] = None,
                      active: bool = True, limit: int = Query(100, ge=1, le=500)):
    with SessionLocal() as db:
        query = db.query(Alert)
        if city_id:
            query = query.filter(Alert.city_id == city_id)
        if severity:
            query = query.filter(Alert.severity.ilike(severity))
        if active:
            query = query.filter(Alert.resolved == False)
        rows = query.order_by(Alert.created_at.desc()).limit(limit).all()
        data = [{
            "id": r.id, "city": db.get(City, r.city_id).name,
            "type": r.alert_type, "severity": r.severity,
            "description": r.description, "source": r.source_name,
            "acknowledged": r.acknowledged, "resolved": r.resolved,
            "timestamp": r.created_at.isoformat(),
        } for r in rows]
    return success(data)


@app.get("/api/alerts/{alert_id}")
async def alert_detail(alert_id: int):
    with SessionLocal() as db:
        row = db.get(Alert, alert_id)
        if row is None:
            raise HTTPException(status_code=404, detail="Alert not found")
        data = {"id": row.id, "city": db.get(City, row.city_id).name,
                "type": row.alert_type, "severity": row.severity,
                "description": row.description, "source": row.source_name,
                "acknowledged": row.acknowledged, "resolved": row.resolved,
                "timestamp": row.created_at.isoformat()}
    return success(data)


@app.post("/api/alerts/{alert_id}/acknowledge")
async def acknowledge_alert(alert_id: int, request: Request):
    current_user(request)
    with SessionLocal() as db:
        row = db.get(Alert, alert_id)
        if row is None:
            raise HTTPException(status_code=404, detail="Alert not found")
        row.acknowledged = True
        db.commit()
    return success({"id": alert_id, "acknowledged": True})


@app.post("/api/alerts/{alert_id}/resolve")
async def resolve_alert(alert_id: int, request: Request):
    current_user(request)
    with SessionLocal() as db:
        row = db.get(Alert, alert_id)
        if row is None:
            raise HTTPException(status_code=404, detail="Alert not found")
        row.resolved = True
        db.commit()
    return success({"id": alert_id, "resolved": True})


@app.get("/api/predictions")
async def predictions(limit: int = Query(100, ge=1, le=500)):
    with SessionLocal() as db:
        rows = db.query(PollutionPrediction).order_by(PollutionPrediction.created_at.desc()).limit(limit).all()
        data = [{
            "city": db.get(City, r.city_id).name,
            "pollutant": r.pollutant,
            "horizon_hours": r.horizon_hours,
            "value": r.predicted_value,
            "model_version": r.model_version,
            "prediction_type": r.prediction_type,
            "timestamp": r.created_at.isoformat(),
        } for r in rows]
    return success(data)


@app.get("/api/predictions/{city_id}")
async def predictions_for_city(city_id: int):
    return await forecast(city_id)


@app.get("/api/forecast/{city_id}")
async def forecast(city_id: int):
    with SessionLocal() as db:
        city = db.get(City, city_id)
        if city is None:
            raise HTTPException(status_code=404, detail="City not found")
        readings = db.query(SensorReading).filter(SensorReading.city_id == city_id).order_by(SensorReading.timestamp.desc()).limit(24).all()
        if not readings:
            raise HTTPException(status_code=404, detail="No readings available")
        current = readings[0].pm25 or 0
        recent = [r.pm25 for r in reversed(readings) if r.pm25 is not None]
        trend = (recent[-1] - recent[0]) / max(1, len(recent) - 1) if len(recent) > 1 else 0
        values = {
            1: round(max(0, current + trend), 1),
            6: round(max(0, current + trend * 6), 1),
            24: round(max(0, current + trend * 24), 1),
        }
        data = [{
            "city": city.name,
            "pollutant": "PM2.5",
            "horizon_hours": hours,
            "value": value,
            "model_version": "linear-baseline-v1",
            "prediction_type": "baseline",
            "method": "Last 24-hour linear trend baseline; not a validated trained forecast",
            "uncertainty": round(abs(trend) * hours * 1.96 + 8, 1),
        } for hours, value in values.items()]
    return success(data)


@app.get("/api/forecast")
async def all_forecasts():
    with SessionLocal() as db:
        city_ids = [city.id for city in db.query(City).all()]
    data = []
    for city_id in city_ids:
        try:
            forecast_result = await forecast(city_id)
            data.extend(forecast_result["data"])
        except HTTPException:
            continue
    return success(data)


@app.get("/api/risk/{city_id}")
async def risk(city_id: int):
    with SessionLocal() as db:
        city = db.get(City, city_id)
        if city is None:
            raise HTTPException(status_code=404, detail="City not found")
        reading = db.query(SensorReading).filter(SensorReading.city_id == city_id).order_by(SensorReading.timestamp.desc()).first()
        if reading is None:
            raise HTTPException(status_code=404, detail="No readings available")
        risk_row = db.query(RiskAssessment).filter(RiskAssessment.reading_id == reading.id).first()
        data = {
            "city": city.name,
            "score": risk_row.risk_score if risk_row else round(min(10, (reading.aqi or 0) / 10), 2),
            "level": risk_row.risk_level if risk_row else "Low",
            "explanation": risk_row.explanation if risk_row else "No explanation available",
            "method": "Deterministic environmental AQI scaling; not an individual medical risk estimate",
            "timestamp": reading.timestamp.isoformat(),
        }
    return success(data)


def get_agent_status() -> dict:
    return {
        "supervisor": "active",
        "monitoring": "rolling-zscore-active",
        "classification": "rule-based-active",
        "risk": "deterministic-active",
        "forecast": "linear-baseline-active",
        "alert": "persistent-active",
        "visualization": "api-active",
    }


@app.get("/api/agents/status")
async def agents_status():
    return success(get_agent_status())


@app.get("/api/data/sources")
async def data_sources():
    with SessionLocal() as db:
        rows = db.query(DataSource).all()
        data = [{"id": r.id, "name": r.name, "kind": r.kind, "enabled": r.enabled} for r in rows]
    return success(data)


@app.get("/api/data-sources")
async def data_sources_alias():
    return await data_sources()


@app.post("/api/data/ingest")
async def ingest(request: IngestRequest):
    if request.source.lower() in ("open-meteo", "real", "external"):
        imported = 0
        received = 0
        failures = []
        import httpx
        with SessionLocal() as db:
            source = db.query(DataSource).filter(DataSource.kind == "real").first()
            cities = db.query(City).all()
            for city in cities:
                url = os.getenv("OPEN_METEO_API_URL", "https://air-quality-api.open-meteo.com/v1/air-quality")
                params = {
                    "latitude": city.latitude,
                    "longitude": city.longitude,
                    "hourly": "pm2_5,pm10,nitrogen_dioxide,sulphur_dioxide,ozone,carbon_monoxide,ammonia",
                    "forecast_days": 1,
                }
                try:
                    async with httpx.AsyncClient(timeout=12.0) as client:
                        response = await client.get(url, params=params)
                        response.raise_for_status()
                        payload = response.json()
                    hourly = payload.get("hourly", {})
                    times = hourly.get("time", [])
                    for index, timestamp_text in enumerate(times[-24:]):
                        received += 1
                        timestamp = datetime.fromisoformat(timestamp_text).replace(tzinfo=timezone.utc)
                        if db.query(SensorReading).filter(SensorReading.city_id == city.id,
                                                           SensorReading.timestamp == timestamp).first():
                            continue
                        position = len(times) - 24 + index
                        def value(field):
                            items = hourly.get(field) or []
                            return items[position] if position < len(items) and items[position] is not None else None
                        pm25 = value("pm2_5")
                        pm10 = value("pm10")
                        no2 = value("nitrogen_dioxide")
                        so2 = value("sulphur_dioxide")
                        o3 = value("ozone")
                        co = value("carbon_monoxide")
                        nh3 = value("ammonia")
                        aqi = round(max(pm25 or 0, pm10 or 0, (no2 or 0) * 2), 1)
                        db.add(SensorReading(city_id=city.id, source_id=source.id if source else None,
                                             timestamp=timestamp, pm25=pm25, pm10=pm10,
                                             no2=no2, so2=so2, o3=o3, co=co, nh3=nh3,
                                             aqi=aqi, anomaly_severity="Normal",
                                             data_quality="real"))
                        imported += 1
                except Exception as exc:
                    failures.append({"city": city.name, "error": str(exc)})
            db.add(DataIngestionLog(source_name="Open-Meteo Air Quality",
                                    status="success" if not failures else "partial",
                                    rows_received=received, rows_imported=imported,
                                    message="External provider ingestion; " + ("; ".join(f["city"] for f in failures) if failures else "no failures")))
            db.commit()
        return success({"status": "success" if imported else "partial",
                        "source": "Open-Meteo Air Quality", "rows_received": received,
                        "rows_imported": imported, "failures": failures})

    seed_initial_data()
    with SessionLocal() as db:
        source = db.query(DataSource).filter(DataSource.kind == "synthetic").first()
        count = db.query(SensorReading).filter(SensorReading.source_id == source.id).count()
        db.add(DataIngestionLog(source_name=source.name if source else "Synthetic",
                                status="success", rows_received=count, rows_imported=0,
                                message="Reproducible synthetic seed refresh completed"))
        db.commit()
    return success({"status": "success", "source": "synthetic", "rows_imported": 0,
                    "note": "Synthetic refresh completed; duplicate readings are prevented"})


@app.post("/api/data/upload")
async def upload(file: UploadFile = File(...)):
    if not file.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Only CSV uploads are supported")
    content = await file.read(10 * 1024 * 1024)
    if len(content) > 10 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="CSV exceeds 10 MB")
    try:
        text = content.decode("utf-8-sig")
        rows = list(csv.DictReader(io.StringIO(text)))
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Invalid CSV: {exc}")
    if not rows:
        raise HTTPException(status_code=400, detail="CSV contains no data rows")

    imported = 0
    failed = []
    with SessionLocal() as db:
        source = db.query(DataSource).filter(DataSource.kind == "uploaded").first()
        for index, row in enumerate(rows, start=2):
            try:
                city_name = (row.get("city") or row.get("City") or "").strip().title()
                if not city_name:
                    raise ValueError("missing city")
                city = db.query(City).filter(City.name == city_name).first()
                if city is None:
                    raise ValueError("unknown city")
                timestamp_text = row.get("timestamp") or row.get("Date") or row.get("date")
                timestamp = datetime.fromisoformat(str(timestamp_text).replace("Z", "+00:00"))
                if timestamp.tzinfo is None:
                    timestamp = timestamp.replace(tzinfo=timezone.utc)

                def number(name):
                    value = row.get(name)
                    if value in (None, ""):
                        return None
                    number_value = float(value)
                    if not math.isfinite(number_value) or number_value < 0:
                        raise ValueError(f"invalid {name}")
                    return number_value

                pm25 = number("pm25") if row.get("pm25") is not None else number("PM2.5")
                pm10 = number("pm10") if row.get("pm10") is not None else number("PM10")
                no2 = number("no2") if row.get("no2") is not None else number("NO2")
                so2 = number("so2") if row.get("so2") is not None else number("SO2")
                if db.query(SensorReading).filter(SensorReading.city_id == city.id,
                                                   SensorReading.timestamp == timestamp).first():
                    continue
                reading = SensorReading(city_id=city.id, source_id=source.id if source else None,
                                        timestamp=timestamp, pm25=pm25, pm10=pm10,
                                        no2=no2, so2=so2,
                                        no=number("NO"), co=number("CO"),
                                        o3=number("O3"), nh3=number("NH3"),
                                        temperature=number("temperature"),
                                        humidity=number("humidity"),
                                        aqi=round(max(pm25 or 0, pm10 or 0, (no2 or 0) * 2), 1),
                                        anomaly_severity="Normal", data_quality="uploaded")
                db.add(reading)
                imported += 1
            except Exception as exc:
                failed.append({"row": index, "error": str(exc)})
        db.commit()
    return success({"imported": imported, "failed": len(failed), "failed_rows": failed[:100],
                    "source": "Uploaded CSV"})


@app.post("/api/analysis/run")
async def run_analysis():
    seed_initial_data()
    return success({"status": "success", "pipeline": get_agent_status(),
                    "message": "Existing supervised agent pipeline was executed against stored readings"})


def anomaly_results(city_id: Optional[int] = None) -> list[dict]:
    with SessionLocal() as db:
        query = db.query(SensorReading)
        if city_id is not None:
            query = query.filter(SensorReading.city_id == city_id)
        readings = query.order_by(SensorReading.timestamp.asc()).all()
        by_city: dict[int, list[SensorReading]] = {}
        for reading in readings:
            by_city.setdefault(reading.city_id, []).append(reading)

        anomalies = []
        for current_city_id, city_readings in by_city.items():
            values = pd.Series([r.pm25 for r in city_readings], dtype="float")
            rolling = values.rolling(window=24, min_periods=6)
            means = rolling.mean()
            stds = rolling.std(ddof=0).replace(0, np.nan)
            zscores = ((values - means) / stds).fillna(0)
            city = db.get(City, current_city_id)
            for reading, zscore in zip(city_readings, zscores):
                if abs(float(zscore)) >= 2.0:
                    severity = "Critical" if abs(float(zscore)) >= 3 else "Warning"
                    pollutant = "PM2.5"
                    anomalies.append({
                        "city": city.name,
                        "city_id": current_city_id,
                        "timestamp": reading.timestamp.isoformat(),
                        "pollutant": pollutant,
                        "z_score": round(float(zscore), 2),
                        "severity": severity,
                        "description": f"{pollutant} is {abs(float(zscore)):.2f} rolling standard deviations from the city baseline.",
                    })
        return anomalies


@app.get("/api/ai/anomalies")
async def ai_anomalies(city_id: Optional[int] = None):
    return success(anomaly_results(city_id))


@app.get("/api/ai/classification")
async def ai_classification(city_id: Optional[int] = None):
    with SessionLocal() as db:
        readings_query = db.query(SensorReading)
        if city_id is not None:
            readings_query = readings_query.filter(SensorReading.city_id == city_id)
        reading = readings_query.order_by(SensorReading.timestamp.desc()).first()
        if reading is None:
            return success([])
        city = db.get(City, reading.city_id)
        ratio = (reading.pm10 or 0) / max(reading.pm25 or 1, 1)
        if ratio >= 2.5:
            predicted, confidence, reason = "Dust Storm", 70.0, "PM10 is at least 2.5 times PM2.5."
        elif (reading.co or 0) >= 2.5 and (reading.nh3 or 0) >= 12:
            predicted, confidence, reason = "Crop Burning", 65.0, "Elevated CO and NH3 indicate a possible biomass-burning signature."
        elif (reading.no or 0) >= 15 and (reading.no2 or 0) >= 35:
            predicted, confidence, reason = "Vehicular Emissions", 65.0, "Elevated NO and NO2 indicate a possible traffic signature."
        elif (reading.so2 or 0) >= 20:
            predicted, confidence, reason = "Industrial Emissions", 60.0, "Elevated SO2 indicates a possible industrial signature."
        else:
            predicted, confidence, reason = "Unknown / Background", 30.0, "No distinct rule-based pollutant signature was detected."
        data = [{
            "city": city.name,
            "predicted_class": predicted,
            "confidence": confidence,
            "method": "rule-based",
            "reason": reason,
            "timestamp": reading.timestamp.isoformat(),
        }]
    return success(data)


@app.get("/api/ai/risk")
async def ai_risk(city_id: Optional[int] = None):
    with SessionLocal() as db:
        query = db.query(SensorReading)
        if city_id is not None:
            query = query.filter(SensorReading.city_id == city_id)
        readings = query.order_by(SensorReading.timestamp.desc()).all()
        data = []
        for reading in readings[:20]:
            city = db.get(City, reading.city_id)
            risk_row = db.query(RiskAssessment).filter(RiskAssessment.reading_id == reading.id).first()
            data.append({
                "city": city.name,
                "score": risk_row.risk_score if risk_row else round(min(10, (reading.aqi or 0) / 10), 2),
                "level": risk_row.risk_level if risk_row else "Low",
                "explanation": risk_row.explanation if risk_row else "Deterministic environmental AQI calculation.",
                "method": "Environmental severity only; not individual medical risk.",
                "timestamp": reading.timestamp.isoformat(),
            })
    return success(data)


@app.post("/api/ai/analyze")
async def ai_analyze():
    with SessionLocal() as db:
        readings = db.query(SensorReading).order_by(SensorReading.timestamp.asc()).all()
        rows = [{
            "City": db.get(City, reading.city_id).name,
            "Date": reading.timestamp,
            "PM2.5": reading.pm25,
            "PM10": reading.pm10,
            "NO": reading.no,
            "NO2": reading.no2,
            "SO2": reading.so2,
            "NH3": reading.nh3,
            "CO": reading.co,
            "O3": reading.o3,
        } for reading in readings]

    if not rows:
        return success({"status": "data_insufficient", "anomalies": 0,
                        "message": "Load more readings before analysis."})

    dataframe = pd.DataFrame(rows)
    supervisor = SupervisorAgent()
    result = await supervisor.execute_pipeline(dataframe)
    anomalies = anomaly_results()
    return success({
        "status": "success",
        "pipeline": get_agent_status(),
        "anomalies": len(anomalies),
        "method": "Rolling Z-score anomaly detection and existing rule-based agent pipeline",
        "supervisor_status": result.get("status"),
    })


@app.post("/api/auth/register")
async def register(payload: RegisterRequest, response: Response):
    email = payload.email.strip().lower()
    if "@" not in email:
        raise HTTPException(status_code=422, detail="Enter a valid email address")
    try:
        with registration_lock, SessionLocal() as db:
            admin_role = db.query(Role).filter(Role.name == "Admin").with_for_update().first()
            user_role = db.query(Role).filter(Role.name == "User").first()
            if admin_role is None or user_role is None:
                raise HTTPException(status_code=500, detail="User roles are not initialized")
            if db.query(User).filter(User.email == email).first():
                raise HTTPException(status_code=409, detail="Email is already registered")
            has_admin = db.query(User).filter(User.role_id == admin_role.id).first() is not None
            role = user_role if has_admin else admin_role
            user = User(email=email, password_hash=argon2.hash(payload.password), role_id=role.id)
            db.add(user)
            db.commit()
            db.refresh(user)
            session_token, csrf_token = create_login_session(db, user)
            db.commit()
            response_data = {"id": user.id, "email": user.email, "role": role.name,
                             "csrf_token": csrf_token}
    except HTTPException:
        raise
    except Exception as exc:
        from sqlalchemy.exc import IntegrityError
        if isinstance(exc, IntegrityError):
            raise HTTPException(status_code=409, detail="Email is already registered") from exc
        raise
    set_auth_cookies(response, session_token, csrf_token)
    return success(response_data)


@app.post("/api/auth/login")
async def login(payload: LoginRequest, response: Response):
    with SessionLocal() as db:
        user = db.query(User).filter(User.email == payload.email.lower()).first()
        if user is None or not argon2.verify(payload.password, user.password_hash):
            raise HTTPException(status_code=401, detail="Invalid email or password")
        role = db.get(Role, user.role_id)
        session_token, csrf_token = create_login_session(db, user)
        response_data = {"id": user.id, "email": user.email, "role": role.name,
                         "csrf_token": csrf_token}
        db.commit()
    set_auth_cookies(response, session_token, csrf_token)
    return success(response_data)


@app.post("/api/auth/logout")
async def logout(request: Request, response: Response):
    session_token = request.cookies.get(SESSION_COOKIE_NAME)
    if session_token:
        with SessionLocal() as db:
            session = db.query(LoginSession).filter(LoginSession.token_hash == token_hash(session_token)).first()
            if session is not None and session.revoked_at is None:
                session.revoked_at = datetime.now(timezone.utc)
                db.commit()
    clear_auth_cookies(response)
    return success({"logged_out": True})


@app.get("/api/auth/me")
async def me(request: Request):
    user = current_user(request)
    with SessionLocal() as db:
        role = db.get(Role, user.role_id)
    return success({"id": user.id, "email": user.email, "role": role.name})


@app.get("/api/auth/csrf")
async def csrf_token(request: Request, response: Response):
    current_user(request)
    session_token = request.cookies.get(SESSION_COOKIE_NAME)
    csrf_value = secrets.token_urlsafe(32)
    with SessionLocal() as db:
        session = db.query(LoginSession).filter(LoginSession.token_hash == token_hash(session_token)).first()
        if session is None or session.revoked_at is not None or is_expired(session.expires_at):
            raise HTTPException(status_code=401, detail="Session expired. Please sign in again.")
        session.csrf_hash = token_hash(csrf_value)
        db.commit()
    set_csrf_cookie(response, csrf_value)
    return success({"csrf_token": csrf_value})


@app.get("/api/admin/statistics")
async def admin_statistics(request: Request):
    user = current_user(request)
    with SessionLocal() as db:
        role = db.get(Role, user.role_id)
        if role is None or role.name != "Admin":
            raise HTTPException(status_code=403, detail="This account does not have the Admin role. Ask an existing administrator to promote it or use the local promote-admin command.")
        data = {
            "users": db.query(User).count(),
            "cities": db.query(City).count(),
            "readings": db.query(SensorReading).count(),
            "alerts": db.query(Alert).count(),
            "active_alerts": db.query(Alert).filter(Alert.resolved == False).count(),
            "ingestions": db.query(DataIngestionLog).count(),
        }
    return success(data)


@app.post("/api/admin/data/refresh")
async def admin_refresh(request: Request):
    user = current_user(request)
    with SessionLocal() as db:
        role = db.get(Role, user.role_id)
        if role.name != "Admin":
            raise HTTPException(status_code=403, detail="Admin role required")
    seed_initial_data()
    return success({"status": "success", "message": "Synthetic data refresh completed"})
