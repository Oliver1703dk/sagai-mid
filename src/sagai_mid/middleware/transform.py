"""ASGI middleware that intercepts requests and transforms bodies via the SAGAI pipeline."""

from __future__ import annotations

import json
import logging
import time
from datetime import UTC, datetime
from typing import Any

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint

from sagai_mid.config import Settings, get_settings
from sagai_mid.detection import detect
from sagai_mid.llm.client import LLMClient
from sagai_mid.middleware.registry import SchemaRegistry
from sagai_mid.resolution import ResolutionStrategy, _merge_usage, resolve
from sagai_mid.resolution.cache import MappingCache
from sagai_mid.safeguards import safeguard

logger = logging.getLogger(__name__)

_INTERCEPTED_METHODS = {"POST", "PUT", "PATCH"}


class TransformMiddleware(BaseHTTPMiddleware):
    """Intercept request bodies and transform them to match a target schema.

    Only POST/PUT/PATCH requests to registered routes are intercepted.
    On pipeline failure, the original body is forwarded unchanged (graceful
    degradation).
    """

    def __init__(
        self,
        app: Any,
        *,
        registry: SchemaRegistry,
        llm_client: LLMClient,
        cache: MappingCache,
        settings: Settings | None = None,
    ) -> None:
        super().__init__(app)
        self._registry = registry
        self._llm_client = llm_client
        self._cache = cache
        self._settings = settings or get_settings()

    def _record_event(
        self,
        request: Request,
        *,
        strategy: str = "",
        cache_hit: bool = False,
        safeguard_method: str | None = None,
        latency_ms: float = 0.0,
        token_count: int = 0,
        error: str | None = None,
    ) -> None:
        collector = getattr(request.app.state, "metrics", None)
        if collector is None:
            return
        from sagai_mid.monitoring.metrics import ResolutionEvent

        collector.record(
            ResolutionEvent(
                route=request.url.path,
                strategy=strategy,
                cache_hit=cache_hit,
                safeguard_method=safeguard_method,
                latency_ms=latency_ms,
                token_count=token_count,
                error=error,
                timestamp=datetime.now(tz=UTC),
            )
        )

    async def dispatch(
        self,
        request: Request,
        call_next: RequestResponseEndpoint,
    ) -> Response:
        # 1. Only intercept write methods
        if request.method not in _INTERCEPTED_METHODS:
            return await call_next(request)

        # 2. Lookup route in registry
        route_config = self._registry.lookup(request.url.path)
        if route_config is None:
            return await call_next(request)

        # 3. Read body — empty or non-JSON → pass through
        raw_body = await request.body()
        if not raw_body:
            return await call_next(request)

        try:
            source_data = json.loads(raw_body)
        except (json.JSONDecodeError, UnicodeDecodeError):
            return await call_next(request)

        # 4. Determine strategy (header override or registry default)
        strategy = route_config.strategy
        strategy_header = request.headers.get("x-sagai-strategy")
        if strategy_header:
            try:
                strategy = ResolutionStrategy(strategy_header.upper())
            except ValueError:
                pass  # ignore invalid header, use default

        # 5. Run the pipeline
        try:
            start = time.monotonic()

            # Detection
            mismatch_report = await detect(
                route_config.source_schema,
                route_config.target_schema,
                route_config.source_name,
                route_config.target_name,
                self._llm_client,
            )

            # Compatible → pass through
            if mismatch_report.compatible:
                return await call_next(request)

            # Resolution
            resolution_result = await resolve(
                route_config.source_schema,
                route_config.target_schema,
                source_data,
                mismatch_report,
                strategy,
                self._llm_client,
                self._cache,
            )

            # Safeguard
            safeguard_result = await safeguard(
                resolution_result.transformed_data,
                source_data,
                route_config.source_schema,
                route_config.target_schema,
                mismatch_report,
                self._llm_client,
                self._settings,
                schema_mapping=resolution_result.schema_mapping,
            )

            elapsed_ms = round((time.monotonic() - start) * 1000)
            total_usage = _merge_usage(resolution_result.total_usage, safeguard_result.total_usage)

            # Replace request body
            request._body = json.dumps(safeguard_result.data, ensure_ascii=False).encode("utf-8")

            # Forward to downstream handler
            response = await call_next(request)

            # Attach metadata headers
            response.headers["X-SAGAI-Transformed"] = "true"
            response.headers["X-SAGAI-Strategy"] = str(resolution_result.strategy)
            response.headers["X-SAGAI-Latency-Ms"] = str(elapsed_ms)
            response.headers["X-SAGAI-Total-Tokens"] = str(total_usage.total_tokens)
            response.headers["X-SAGAI-Cache-Hit"] = str(resolution_result.cache_hit).lower()
            response.headers["X-SAGAI-Safeguard-Method"] = str(safeguard_result.method)

            self._record_event(
                request,
                strategy=str(resolution_result.strategy),
                cache_hit=resolution_result.cache_hit,
                safeguard_method=str(safeguard_result.method),
                latency_ms=elapsed_ms,
                token_count=total_usage.total_tokens,
            )

            return response

        except Exception:
            logger.exception("SAGAI pipeline failed — forwarding original request")
            elapsed_ms = round((time.monotonic() - start) * 1000)
            self._record_event(request, latency_ms=elapsed_ms, error="pipeline_failed")
            response = await call_next(request)
            response.headers["X-SAGAI-Error"] = "pipeline_failed"
            return response
