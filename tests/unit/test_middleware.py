"""Tests for the TransformMiddleware (mocked pipeline)."""

from __future__ import annotations

import json
from unittest.mock import AsyncMock, patch

import httpx
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from httpx import ASGITransport

from sagai_mid.config import Settings
from sagai_mid.llm.schemas import MismatchReport, TokenUsage
from sagai_mid.middleware.registry import RouteConfig, SchemaRegistry
from sagai_mid.middleware.transform import TransformMiddleware
from sagai_mid.monitoring.metrics import MetricsCollector
from sagai_mid.resolution import ResolutionResult, ResolutionStrategy
from sagai_mid.resolution.cache import MappingCache
from sagai_mid.safeguards import SafeguardMethod, SafeguardResult
from sagai_mid.safeguards.validator import ValidationResult

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_settings() -> Settings:
    return Settings(
        openai_api_key="sk-test-fake",  # type: ignore[arg-type]
        cache_enabled=False,
    )


def _make_app(registry: SchemaRegistry | None = None) -> FastAPI:
    """Build a minimal FastAPI app with the TransformMiddleware and a /target endpoint."""
    app = FastAPI()
    settings = _make_settings()
    reg = registry or SchemaRegistry()

    # Metrics collector for recording pipeline events
    app.state.metrics = MetricsCollector(max_size=100)

    # Mock LLM client (won't be called — pipeline is mocked)
    mock_client = AsyncMock()

    app.add_middleware(
        TransformMiddleware,
        registry=reg,
        llm_client=mock_client,
        cache=MappingCache(settings=settings),
        settings=settings,
    )

    @app.post("/target")
    async def target_endpoint(request: Request) -> JSONResponse:
        raw = await request.body()
        try:
            body = json.loads(raw) if raw else None
        except (json.JSONDecodeError, UnicodeDecodeError):
            body = None
        return JSONResponse(content={"received": body})

    @app.put("/target")
    async def target_put(request: Request) -> JSONResponse:
        body = await request.json()
        return JSONResponse(content={"received": body})

    @app.patch("/target")
    async def target_patch(request: Request) -> JSONResponse:
        body = await request.json()
        return JSONResponse(content={"received": body})

    @app.get("/target")
    async def target_get() -> JSONResponse:
        return JSONResponse(content={"method": "GET"})

    return app


def _registry_with_target() -> SchemaRegistry:
    reg = SchemaRegistry()
    reg.register(
        "/target",
        RouteConfig(
            source_schema={"type": "object", "properties": {"a": {"type": "integer"}}},
            target_schema={"type": "object", "properties": {"b": {"type": "integer"}}},
            source_name="src",
            target_name="tgt",
        ),
    )
    return reg


def _mismatch_report(*, compatible: bool = False) -> MismatchReport:
    return MismatchReport(
        source_schema_name="src",
        target_schema_name="tgt",
        mismatches=[]
        if compatible
        else [
            {
                "source_path": "a",
                "target_path": "b",
                "mismatch_type": "NAME_MISMATCH",
                "severity": "LOW",
                "description": "different name",
            }
        ],
        summary="test",
        compatible=compatible,
    )


def _resolution_result(*, cache_hit: bool = False) -> ResolutionResult:
    return ResolutionResult(
        transformed_data={"b": 42},
        strategy=ResolutionStrategy.DIRECT,
        cache_hit=cache_hit,
        total_usage=TokenUsage(prompt_tokens=10, completion_tokens=5, total_tokens=15),
    )


def _safeguard_result() -> SafeguardResult:
    return SafeguardResult(
        data={"b": 42},
        method=SafeguardMethod.PASS_THROUGH,
        validation_result=ValidationResult(valid=True, errors=[]),
        total_usage=TokenUsage(prompt_tokens=0, completion_tokens=0, total_tokens=0),
    )


def _client(app: FastAPI) -> httpx.AsyncClient:
    return httpx.AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://testserver",
    )


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

_PATCH_BASE = "sagai_mid.middleware.transform"


async def test_get_request_passes_through() -> None:
    app = _make_app(_registry_with_target())
    async with _client(app) as client:
        resp = await client.get("/target")
    assert resp.status_code == 200
    assert resp.json() == {"method": "GET"}
    assert "X-SAGAI-Transformed" not in resp.headers


async def test_unregistered_path_passes_through() -> None:
    app = _make_app()  # empty registry
    async with _client(app) as client:
        resp = await client.post("/target", json={"a": 1})
    assert resp.status_code == 200
    assert resp.json() == {"received": {"a": 1}}
    assert "X-SAGAI-Transformed" not in resp.headers


async def test_empty_body_passes_through() -> None:
    app = _make_app(_registry_with_target())
    async with _client(app) as client:
        resp = await client.post("/target", content=b"")
    # Empty body → middleware passes through → endpoint gets empty body → may fail
    # The key assertion: middleware did NOT intercept
    assert "X-SAGAI-Transformed" not in resp.headers


async def test_non_json_body_passes_through() -> None:
    app = _make_app(_registry_with_target())
    async with _client(app) as client:
        resp = await client.post(
            "/target",
            content=b"plain text",
            headers={"content-type": "text/plain"},
        )
    # Non-JSON → middleware passes through → endpoint may fail to parse
    # The key assertion: middleware did NOT intercept
    assert "X-SAGAI-Transformed" not in resp.headers


@patch(f"{_PATCH_BASE}.safeguard", new_callable=AsyncMock)
@patch(f"{_PATCH_BASE}.resolve", new_callable=AsyncMock)
@patch(f"{_PATCH_BASE}.detect", new_callable=AsyncMock)
async def test_registered_path_transforms_body(
    mock_detect: AsyncMock,
    mock_resolve: AsyncMock,
    mock_safeguard: AsyncMock,
) -> None:
    mock_detect.return_value = _mismatch_report(compatible=False)
    mock_resolve.return_value = _resolution_result()
    mock_safeguard.return_value = _safeguard_result()

    app = _make_app(_registry_with_target())
    async with _client(app) as client:
        resp = await client.post("/target", json={"a": 1})

    assert resp.status_code == 200
    assert resp.json() == {"received": {"b": 42}}
    mock_detect.assert_awaited_once()
    mock_resolve.assert_awaited_once()
    mock_safeguard.assert_awaited_once()


@patch(f"{_PATCH_BASE}.safeguard", new_callable=AsyncMock)
@patch(f"{_PATCH_BASE}.resolve", new_callable=AsyncMock)
@patch(f"{_PATCH_BASE}.detect", new_callable=AsyncMock)
async def test_response_headers_set(
    mock_detect: AsyncMock,
    mock_resolve: AsyncMock,
    mock_safeguard: AsyncMock,
) -> None:
    mock_detect.return_value = _mismatch_report(compatible=False)
    mock_resolve.return_value = _resolution_result()
    mock_safeguard.return_value = _safeguard_result()

    app = _make_app(_registry_with_target())
    async with _client(app) as client:
        resp = await client.post("/target", json={"a": 1})

    assert resp.headers["x-sagai-transformed"] == "true"
    assert resp.headers["x-sagai-strategy"] == "DIRECT"
    assert "x-sagai-latency-ms" in resp.headers
    assert resp.headers["x-sagai-total-tokens"] == "15"
    assert resp.headers["x-sagai-cache-hit"] == "false"
    assert resp.headers["x-sagai-safeguard-method"] == "PASS_THROUGH"


@patch(f"{_PATCH_BASE}.detect", new_callable=AsyncMock)
async def test_compatible_schemas_pass_through(mock_detect: AsyncMock) -> None:
    mock_detect.return_value = _mismatch_report(compatible=True)

    app = _make_app(_registry_with_target())
    async with _client(app) as client:
        resp = await client.post("/target", json={"a": 1})

    assert resp.status_code == 200
    # Original body forwarded unchanged
    assert resp.json() == {"received": {"a": 1}}
    assert "X-SAGAI-Transformed" not in resp.headers


@patch(f"{_PATCH_BASE}.detect", new_callable=AsyncMock)
async def test_pipeline_error_forwards_original(mock_detect: AsyncMock) -> None:
    mock_detect.side_effect = RuntimeError("LLM exploded")

    app = _make_app(_registry_with_target())
    async with _client(app) as client:
        resp = await client.post("/target", json={"a": 1})

    assert resp.status_code == 200
    assert resp.json() == {"received": {"a": 1}}
    assert resp.headers["x-sagai-error"] == "pipeline_failed"


@patch(f"{_PATCH_BASE}.safeguard", new_callable=AsyncMock)
@patch(f"{_PATCH_BASE}.resolve", new_callable=AsyncMock)
@patch(f"{_PATCH_BASE}.detect", new_callable=AsyncMock)
async def test_strategy_header_override(
    mock_detect: AsyncMock,
    mock_resolve: AsyncMock,
    mock_safeguard: AsyncMock,
) -> None:
    mock_detect.return_value = _mismatch_report(compatible=False)
    codegen_result = ResolutionResult(
        transformed_data={"b": 42},
        strategy=ResolutionStrategy.CODEGEN,
        cache_hit=False,
        total_usage=TokenUsage(prompt_tokens=20, completion_tokens=10, total_tokens=30),
    )
    mock_resolve.return_value = codegen_result
    mock_safeguard.return_value = _safeguard_result()

    app = _make_app(_registry_with_target())
    async with _client(app) as client:
        resp = await client.post(
            "/target",
            json={"a": 1},
            headers={"X-SAGAI-Strategy": "CODEGEN"},
        )

    assert resp.status_code == 200
    # Verify resolve was called with CODEGEN strategy
    call_args = mock_resolve.call_args
    assert call_args[0][4] == ResolutionStrategy.CODEGEN


@patch(f"{_PATCH_BASE}.safeguard", new_callable=AsyncMock)
@patch(f"{_PATCH_BASE}.resolve", new_callable=AsyncMock)
@patch(f"{_PATCH_BASE}.detect", new_callable=AsyncMock)
async def test_put_and_patch_intercepted(
    mock_detect: AsyncMock,
    mock_resolve: AsyncMock,
    mock_safeguard: AsyncMock,
) -> None:
    mock_detect.return_value = _mismatch_report(compatible=False)
    mock_resolve.return_value = _resolution_result()
    mock_safeguard.return_value = _safeguard_result()

    app = _make_app(_registry_with_target())
    async with _client(app) as client:
        resp_put = await client.put("/target", json={"a": 1})
        resp_patch = await client.patch("/target", json={"a": 1})

    assert resp_put.headers["x-sagai-transformed"] == "true"
    assert resp_patch.headers["x-sagai-transformed"] == "true"


@patch(f"{_PATCH_BASE}.safeguard", new_callable=AsyncMock)
@patch(f"{_PATCH_BASE}.resolve", new_callable=AsyncMock)
@patch(f"{_PATCH_BASE}.detect", new_callable=AsyncMock)
async def test_token_usage_in_headers(
    mock_detect: AsyncMock,
    mock_resolve: AsyncMock,
    mock_safeguard: AsyncMock,
) -> None:
    mock_detect.return_value = _mismatch_report(compatible=False)
    mock_resolve.return_value = ResolutionResult(
        transformed_data={"b": 42},
        strategy=ResolutionStrategy.DIRECT,
        total_usage=TokenUsage(prompt_tokens=100, completion_tokens=50, total_tokens=150),
    )
    mock_safeguard.return_value = SafeguardResult(
        data={"b": 42},
        method=SafeguardMethod.ENSEMBLE,
        validation_result=ValidationResult(valid=True, errors=[]),
        total_usage=TokenUsage(prompt_tokens=200, completion_tokens=100, total_tokens=300),
    )

    app = _make_app(_registry_with_target())
    async with _client(app) as client:
        resp = await client.post("/target", json={"a": 1})

    assert resp.headers["x-sagai-total-tokens"] == "450"


@patch(f"{_PATCH_BASE}.safeguard", new_callable=AsyncMock)
@patch(f"{_PATCH_BASE}.resolve", new_callable=AsyncMock)
@patch(f"{_PATCH_BASE}.detect", new_callable=AsyncMock)
async def test_cache_hit_in_headers(
    mock_detect: AsyncMock,
    mock_resolve: AsyncMock,
    mock_safeguard: AsyncMock,
) -> None:
    mock_detect.return_value = _mismatch_report(compatible=False)
    mock_resolve.return_value = _resolution_result(cache_hit=True)
    mock_safeguard.return_value = _safeguard_result()

    app = _make_app(_registry_with_target())
    async with _client(app) as client:
        resp = await client.post("/target", json={"a": 1})

    assert resp.headers["x-sagai-cache-hit"] == "true"


# ---------------------------------------------------------------------------
# Metrics recording tests
# ---------------------------------------------------------------------------


@patch(f"{_PATCH_BASE}.safeguard", new_callable=AsyncMock)
@patch(f"{_PATCH_BASE}.resolve", new_callable=AsyncMock)
@patch(f"{_PATCH_BASE}.detect", new_callable=AsyncMock)
async def test_metrics_recorded_on_success(
    mock_detect: AsyncMock,
    mock_resolve: AsyncMock,
    mock_safeguard: AsyncMock,
) -> None:
    mock_detect.return_value = _mismatch_report(compatible=False)
    mock_resolve.return_value = _resolution_result()
    mock_safeguard.return_value = _safeguard_result()

    app = _make_app(_registry_with_target())
    async with _client(app) as client:
        await client.post("/target", json={"a": 1})

    events = app.state.metrics.events()
    assert len(events) == 1
    evt = events[0]
    assert evt.route == "/target"
    assert evt.strategy == "DIRECT"
    assert evt.cache_hit is False
    assert evt.safeguard_method == "PASS_THROUGH"
    assert evt.token_count == 15
    assert evt.error is None


@patch(f"{_PATCH_BASE}.detect", new_callable=AsyncMock)
async def test_metrics_recorded_on_error(mock_detect: AsyncMock) -> None:
    mock_detect.side_effect = RuntimeError("LLM exploded")

    app = _make_app(_registry_with_target())
    async with _client(app) as client:
        await client.post("/target", json={"a": 1})

    events = app.state.metrics.events()
    assert len(events) == 1
    evt = events[0]
    assert evt.route == "/target"
    assert evt.error == "pipeline_failed"
