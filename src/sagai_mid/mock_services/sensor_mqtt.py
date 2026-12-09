"""Mock IoT sensor REST bridge (simulates MQTT-to-REST)."""

from __future__ import annotations

from fastapi import APIRouter
from fastapi.responses import JSONResponse

router = APIRouter(prefix="/mock/sensor", tags=["mock-sensor"])

_readings: list[dict] = []

_LATEST_READING = {
    "device_id": "sensor-042",
    "temp_celsius": 22.0,
    "humidity_pct": 65.0,
    "battery_volts": 3.7,
    "ts": "2026-06-23T10:15:00Z",
}


@router.get("/latest")
async def get_latest() -> JSONResponse:
    return JSONResponse(content=_LATEST_READING)


@router.post("/readings")
async def post_reading(data: dict) -> JSONResponse:
    _readings.append(data)
    return JSONResponse(content={"status": "stored"})
