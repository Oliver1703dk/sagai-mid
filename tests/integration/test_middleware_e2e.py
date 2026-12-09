"""End-to-end middleware tests with real pipeline but mocked LLM."""

from __future__ import annotations

import json
from unittest.mock import AsyncMock, MagicMock

import httpx
from fastapi import Request
from fastapi.responses import JSONResponse
from httpx import ASGITransport

from sagai_mid.app import create_app
from sagai_mid.config import Settings
from sagai_mid.llm.client import LLMClient
from sagai_mid.llm.schemas import (
    AdapterCode,
    FieldMapping,
    LLMResult,
    Mismatch,
    MismatchReport,
    MismatchSeverity,
    MismatchType,
    SchemaMapping,
    TokenUsage,
    TransformedData,
    TransformType,
)
from sagai_mid.middleware.registry import RouteConfig, SchemaRegistry
from sagai_mid.resolution import ResolutionStrategy
from sagai_mid.resolution.cache import MappingCache

# ---------------------------------------------------------------------------
# Shared fixtures
# ---------------------------------------------------------------------------


def _settings() -> Settings:
    return Settings(
        openai_api_key="sk-test-fake",  # type: ignore[arg-type]
        cache_enabled=True,
        ensemble_runs=1,
    )


_SOURCE_SCHEMA: dict = {
    "type": "object",
    "properties": {
        "city": {"type": "string"},
        "temp_c": {"type": "number"},
    },
    "required": ["city", "temp_c"],
}

_TARGET_SCHEMA: dict = {
    "type": "object",
    "properties": {
        "location": {"type": "string"},
        "temp_f": {"type": "number"},
    },
    "required": ["location", "temp_f"],
}

_SOURCE_DATA = {"city": "Amsterdam", "temp_c": 20.0}
_TRANSFORMED_DATA = {"location": "Amsterdam", "temp_f": 68.0}


def _mock_llm_client() -> MagicMock:
    """Create a mock LLMClient whose parse() returns context-appropriate results."""
    client = MagicMock(spec=LLMClient)
    client.close = AsyncMock()

    async def _parse(model_class, system_prompt_file, user_content, **kwargs):
        usage = TokenUsage(prompt_tokens=50, completion_tokens=25, total_tokens=75)

        if model_class is MismatchReport:
            return LLMResult(
                parsed=MismatchReport(
                    source_schema_name="src",
                    target_schema_name="tgt",
                    mismatches=[
                        Mismatch(
                            source_path="city",
                            target_path="location",
                            mismatch_type=MismatchType.NAME_MISMATCH,
                            severity=MismatchSeverity.LOW,
                            description="city → location rename",
                        ),
                        Mismatch(
                            source_path="temp_c",
                            target_path="temp_f",
                            mismatch_type=MismatchType.UNIT_MISMATCH,
                            severity=MismatchSeverity.HIGH,
                            description="Celsius → Fahrenheit",
                        ),
                    ],
                    summary="2 mismatches",
                    compatible=False,
                ),
                usage=usage,
                model="gpt-4o",
            )

        if model_class is SchemaMapping:
            return LLMResult(
                parsed=SchemaMapping(
                    source_schema_name="src",
                    target_schema_name="tgt",
                    field_mappings=[
                        FieldMapping(
                            source_field="city",
                            target_field="location",
                            transform_type=TransformType.RENAME,
                            confidence=0.95,
                        ),
                        FieldMapping(
                            source_field="temp_c",
                            target_field="temp_f",
                            transform_type=TransformType.UNIT_CONVERT,
                            transform_expression="value * 9/5 + 32",
                            confidence=0.99,
                        ),
                    ],
                ),
                usage=usage,
                model="gpt-4o",
            )

        if model_class is TransformedData:
            return LLMResult(
                parsed=TransformedData(data=json.dumps(_TRANSFORMED_DATA), notes="Transformed"),
                usage=usage,
                model="gpt-4o",
            )

        if model_class is AdapterCode:
            return LLMResult(
                parsed=AdapterCode(
                    function_name="transform",
                    function_code=(
                        "def transform(data: dict) -> dict:\n"
                        "    return {\n"
                        "        'location': data.get('city', ''),\n"
                        "        'temp_f': round(data.get('temp_c', 0) * 9/5 + 32, 1),\n"
                        "    }\n"
                    ),
                    description="Transform source to target",
                    test_input=json.dumps(_SOURCE_DATA),
                    expected_output=json.dumps(_TRANSFORMED_DATA),
                ),
                usage=usage,
                model="gpt-4o",
            )

        raise ValueError(f"Unexpected model_class: {model_class}")

    client.parse = AsyncMock(side_effect=_parse)
    return client


def _build_app(
    *,
    register_route: bool = True,
    strategy: ResolutionStrategy = ResolutionStrategy.DIRECT,
) -> tuple:
    """Build a fully-wired app with a /target endpoint and optional route registration."""
    settings = _settings()
    registry = SchemaRegistry()
    llm = _mock_llm_client()
    cache = MappingCache(settings=settings)

    if register_route:
        registry.register(
            "/target",
            RouteConfig(
                source_schema=_SOURCE_SCHEMA,
                target_schema=_TARGET_SCHEMA,
                source_name="src",
                target_name="tgt",
                strategy=strategy,
            ),
        )

    app = create_app(
        registry=registry,
        settings=settings,
        llm_client=llm,
        cache=cache,
    )

    @app.post("/target")
    async def target_endpoint(request: Request) -> JSONResponse:
        body = await request.json()
        return JSONResponse(content={"received": body})

    return app, llm, cache


def _client(app) -> httpx.AsyncClient:
    return httpx.AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://testserver",
    )


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


async def test_health_endpoint() -> None:
    app, _, _ = _build_app()
    async with _client(app) as client:
        resp = await client.get("/health")

    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "healthy"
    assert data["version"] == "0.1.0"
    assert data["registry_routes"] == 1
    assert data["cache_enabled"] is True


async def test_e2e_direct_transform() -> None:
    app, _, _ = _build_app(strategy=ResolutionStrategy.DIRECT)
    async with _client(app) as client:
        resp = await client.post("/target", json=_SOURCE_DATA)

    assert resp.status_code == 200
    assert resp.json() == {"received": _TRANSFORMED_DATA}
    assert resp.headers["x-sagai-transformed"] == "true"
    assert resp.headers["x-sagai-strategy"] == "DIRECT"


async def test_e2e_codegen_transform() -> None:
    app, _, _ = _build_app(strategy=ResolutionStrategy.CODEGEN)
    async with _client(app) as client:
        resp = await client.post("/target", json=_SOURCE_DATA)

    assert resp.status_code == 200
    received = resp.json()["received"]
    assert received["location"] == "Amsterdam"
    assert abs(received["temp_f"] - 68.0) < 0.1
    assert resp.headers["x-sagai-strategy"] == "CODEGEN"


async def test_e2e_cache_reuse() -> None:
    app, _, cache = _build_app(strategy=ResolutionStrategy.DIRECT)
    async with _client(app) as client:
        # First request — cache miss
        resp1 = await client.post("/target", json=_SOURCE_DATA)
        assert resp1.headers["x-sagai-cache-hit"] == "false"

        # Second request — cache hit (mapping cached)
        resp2 = await client.post("/target", json=_SOURCE_DATA)
        assert resp2.headers["x-sagai-cache-hit"] == "true"


async def test_passthrough_no_registry_match() -> None:
    app, _, _ = _build_app(register_route=False)
    async with _client(app) as client:
        resp = await client.post("/target", json=_SOURCE_DATA)

    assert resp.status_code == 200
    assert resp.json() == {"received": _SOURCE_DATA}
    assert "x-sagai-transformed" not in resp.headers


async def test_error_recovery() -> None:
    app, llm, _ = _build_app()
    # Make LLM raise on all calls
    llm.parse = AsyncMock(side_effect=RuntimeError("LLM down"))

    async with _client(app) as client:
        resp = await client.post("/target", json=_SOURCE_DATA)

    assert resp.status_code == 200
    # Original body forwarded unchanged
    assert resp.json() == {"received": _SOURCE_DATA}
    assert resp.headers["x-sagai-error"] == "pipeline_failed"


async def test_metrics_endpoint_after_pipeline() -> None:
    app, _, _ = _build_app(strategy=ResolutionStrategy.DIRECT)
    async with _client(app) as client:
        # Trigger a pipeline run
        await client.post("/target", json=_SOURCE_DATA)

        # Check /metrics
        resp = await client.get("/metrics")

    assert resp.status_code == 200
    data = resp.json()
    assert data["total_requests"] >= 1
    assert data["total_tokens"] > 0
    assert "strategy_counts" in data
