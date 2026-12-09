"""Mock weather REST API (v1 flat / v2 nested)."""

from __future__ import annotations

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from sagai_mid.mock_services import load_schema

router = APIRouter(prefix="/mock/weather", tags=["mock-weather"])

_store: list[dict] = []

# Canned sample data
_V1_SAMPLE = {
    "city": "Amsterdam",
    "temperature_celsius": 18.5,
    "humidity_percent": 72,
    "wind_speed_kmh": 15.3,
    "timestamp": "2026-06-23T14:30:00Z",
}

_V2_SAMPLE = {
    "location": {"name": "Amsterdam"},
    "measurements": {
        "temp_f": 65.3,
        "humidity": 72.0,
        "wind_mph": 9.51,
    },
    "recorded_at": 1782225000,
}


@router.get("/v1")
async def get_weather_v1() -> JSONResponse:
    return JSONResponse(content=_V1_SAMPLE)


@router.get("/v2")
async def get_weather_v2() -> JSONResponse:
    return JSONResponse(content=_V2_SAMPLE)


@router.post("/ingest")
async def ingest_weather(data: dict) -> JSONResponse:
    _store.append(data)
    return JSONResponse(content={"status": "accepted"})


@router.get("/schema/{version}")
async def get_schema(version: str) -> JSONResponse:
    schema = load_schema(f"weather_{version}")
    return JSONResponse(content=schema)
