"""Integration tests for mock downstream services."""

from __future__ import annotations

import httpx
from fastapi import FastAPI
from httpx import ASGITransport

from sagai_mid.mock_services.sensor_mqtt import router as sensor_router
from sagai_mid.mock_services.stock_graphql import graphql_router
from sagai_mid.mock_services.weather_rest import router as weather_router


def _build_app() -> FastAPI:
    """Build a fresh app with all mock routers mounted."""
    app = FastAPI()
    app.include_router(weather_router)
    app.include_router(sensor_router)
    app.include_router(graphql_router, prefix="/mock/graphql")
    return app


def _client(app: FastAPI) -> httpx.AsyncClient:
    return httpx.AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://testserver",
    )


# ---------------------------------------------------------------------------
# Weather REST
# ---------------------------------------------------------------------------


async def test_weather_v1_get() -> None:
    app = _build_app()
    async with _client(app) as client:
        resp = await client.get("/mock/weather/v1")
    assert resp.status_code == 200
    assert "city" in resp.json()


async def test_weather_v2_get() -> None:
    app = _build_app()
    async with _client(app) as client:
        resp = await client.get("/mock/weather/v2")
    assert resp.status_code == 200
    assert "location" in resp.json()


async def test_weather_ingest_post() -> None:
    app = _build_app()
    async with _client(app) as client:
        resp = await client.post("/mock/weather/ingest", json={"city": "Berlin", "temp": 20})
    assert resp.status_code == 200
    assert resp.json()["status"] == "accepted"


async def test_weather_schema_endpoint() -> None:
    app = _build_app()
    async with _client(app) as client:
        resp = await client.get("/mock/weather/schema/v1")
    assert resp.status_code == 200
    data = resp.json()
    assert data["type"] == "object"
    assert "properties" in data


# ---------------------------------------------------------------------------
# Sensor MQTT bridge
# ---------------------------------------------------------------------------


async def test_sensor_latest_get() -> None:
    app = _build_app()
    async with _client(app) as client:
        resp = await client.get("/mock/sensor/latest")
    assert resp.status_code == 200
    assert "device_id" in resp.json()


async def test_sensor_post_reading() -> None:
    app = _build_app()
    async with _client(app) as client:
        resp = await client.post(
            "/mock/sensor/readings",
            json={"device_id": "s-99", "temp_celsius": 25.0},
        )
    assert resp.status_code == 200
    assert resp.json()["status"] == "stored"


async def test_sensor_latest_has_required_fields() -> None:
    app = _build_app()
    async with _client(app) as client:
        resp = await client.get("/mock/sensor/latest")
    data = resp.json()
    for field in ("device_id", "temp_celsius", "ts"):
        assert field in data, f"Missing field: {field}"


# ---------------------------------------------------------------------------
# Stock GraphQL
# ---------------------------------------------------------------------------


async def test_graphql_stock_query() -> None:
    app = _build_app()
    async with _client(app) as client:
        resp = await client.post(
            "/mock/graphql",
            json={"query": '{ stock(symbol: "AAPL") { tickerSymbol companyName } }'},
        )
    assert resp.status_code == 200
    data = resp.json()["data"]["stock"]
    assert data["tickerSymbol"] == "AAPL"
    assert data["companyName"] == "Apple Inc."


async def test_graphql_all_stocks_query() -> None:
    app = _build_app()
    async with _client(app) as client:
        resp = await client.post(
            "/mock/graphql",
            json={"query": "{ allStocks { tickerSymbol } }"},
        )
    assert resp.status_code == 200
    stocks = resp.json()["data"]["allStocks"]
    assert isinstance(stocks, list)
    assert len(stocks) >= 2


async def test_graphql_unknown_stock_returns_null() -> None:
    app = _build_app()
    async with _client(app) as client:
        resp = await client.post(
            "/mock/graphql",
            json={"query": '{ stock(symbol: "ZZZZ") { tickerSymbol } }'},
        )
    assert resp.status_code == 200
    assert resp.json()["data"]["stock"] is None


async def test_graphql_has_expected_fields() -> None:
    app = _build_app()
    async with _client(app) as client:
        resp = await client.post(
            "/mock/graphql",
            json={
                "query": (
                    '{ stock(symbol: "AAPL") { '
                    "tickerSymbol companyName lastPrice priceChange "
                    "percentChange tradingVolume marketCap } }"
                )
            },
        )
    assert resp.status_code == 200
    data = resp.json()["data"]["stock"]
    expected_fields = [
        "tickerSymbol",
        "companyName",
        "lastPrice",
        "priceChange",
        "percentChange",
        "tradingVolume",
        "marketCap",
    ]
    for field in expected_fields:
        assert field in data, f"Missing field: {field}"


async def test_graphql_endpoint_accessible() -> None:
    app = _build_app()
    async with _client(app) as client:
        resp = await client.get("/mock/graphql")
    assert resp.status_code == 200
