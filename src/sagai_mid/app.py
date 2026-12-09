"""FastAPI application factory for SAGAI-MID."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from sagai_mid.config import Settings, get_settings
from sagai_mid.llm.client import LLMClient
from sagai_mid.middleware.registry import SchemaRegistry
from sagai_mid.middleware.transform import TransformMiddleware
from sagai_mid.mock_services.sensor_mqtt import router as sensor_router
from sagai_mid.mock_services.stock_graphql import graphql_router
from sagai_mid.mock_services.weather_rest import router as weather_router
from sagai_mid.monitoring.metrics import MetricsCollector
from sagai_mid.resolution.cache import MappingCache


def create_app(
    *,
    registry: SchemaRegistry | None = None,
    settings: Settings | None = None,
    llm_client: LLMClient | None = None,
    cache: MappingCache | None = None,
) -> FastAPI:
    """Create and configure the FastAPI application.

    All parameters are optional — when ``None``, defaults are constructed
    from environment settings.  This design avoids import-time side effects
    and keeps the factory easily testable.
    """
    cfg = settings or get_settings()
    reg = registry or SchemaRegistry()
    client = llm_client or LLMClient(settings=cfg)
    mapping_cache = cache or MappingCache(settings=cfg)
    collector = MetricsCollector(max_size=cfg.metrics_buffer_size) if cfg.metrics_enabled else None

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        yield
        await client.close()

    app = FastAPI(title="SAGAI-MID", version="0.1.0", lifespan=lifespan)

    # Stash shared resources for endpoint access
    app.state.registry = reg
    app.state.llm_client = client
    app.state.cache = mapping_cache
    app.state.settings = cfg
    app.state.metrics = collector

    # Register the transform middleware
    app.add_middleware(
        TransformMiddleware,
        registry=reg,
        llm_client=client,
        cache=mapping_cache,
        settings=cfg,
    )

    # Mount mock service routers
    app.include_router(weather_router)
    app.include_router(sensor_router)
    app.include_router(graphql_router, prefix="/graphql")

    # Health endpoint
    @app.get("/health")
    async def health() -> dict:
        return {
            "status": "healthy",
            "version": "0.1.0",
            "registry_routes": len(reg),
            "cache_size": mapping_cache.size,
            "cache_enabled": mapping_cache.enabled,
        }

    # Metrics endpoint
    @app.get("/metrics")
    async def metrics() -> dict:
        if collector is None:
            return {"error": "metrics disabled"}
        return collector.summary().model_dump()

    return app


# Module-level instance for ``uvicorn sagai_mid.app:app``
app = create_app()
