"""In-memory metrics collector for SAGAI pipeline resolution events."""

from __future__ import annotations

import math
from collections import deque
from dataclasses import dataclass
from datetime import datetime

from pydantic import BaseModel


@dataclass(frozen=True)
class ResolutionEvent:
    """A single pipeline resolution event."""

    route: str
    strategy: str
    cache_hit: bool
    safeguard_method: str | None
    latency_ms: float
    token_count: int
    error: str | None
    timestamp: datetime


class MetricsSummary(BaseModel):
    """Aggregated metrics computed on-read from the event buffer."""

    total_requests: int
    error_count: int
    error_rate: float
    mean_latency_ms: float
    p95_latency_ms: float
    total_tokens: int
    cache_hit_rate: float
    strategy_counts: dict[str, int]
    safeguard_counts: dict[str, int]
    buffer_size: int
    buffer_capacity: int


class MetricsCollector:
    """Bounded in-memory collector for pipeline resolution events.

    Uses a ``deque(maxlen=N)`` so oldest events are auto-evicted,
    preventing unbounded memory growth.  Summary is computed on-read.
    """

    def __init__(self, max_size: int = 1000) -> None:
        self._events: deque[ResolutionEvent] = deque(maxlen=max_size)
        self._max_size = max_size

    def record(self, event: ResolutionEvent) -> None:
        """Append an event to the buffer."""
        self._events.append(event)

    def summary(self) -> MetricsSummary:
        """Compute aggregate metrics from the current buffer."""
        n = len(self._events)
        if n == 0:
            return MetricsSummary(
                total_requests=0,
                error_count=0,
                error_rate=0.0,
                mean_latency_ms=0.0,
                p95_latency_ms=0.0,
                total_tokens=0,
                cache_hit_rate=0.0,
                strategy_counts={},
                safeguard_counts={},
                buffer_size=0,
                buffer_capacity=self._max_size,
            )

        errors = sum(1 for e in self._events if e.error is not None)
        latencies = sorted(e.latency_ms for e in self._events)
        p95_idx = min(math.ceil(0.95 * n) - 1, n - 1)

        strategy_counts: dict[str, int] = {}
        safeguard_counts: dict[str, int] = {}
        cache_hits = 0
        total_tokens = 0

        for e in self._events:
            if e.strategy:
                strategy_counts[e.strategy] = strategy_counts.get(e.strategy, 0) + 1
            if e.safeguard_method is not None:
                safeguard_counts[e.safeguard_method] = (
                    safeguard_counts.get(e.safeguard_method, 0) + 1
                )
            if e.cache_hit:
                cache_hits += 1
            total_tokens += e.token_count

        return MetricsSummary(
            total_requests=n,
            error_count=errors,
            error_rate=errors / n,
            mean_latency_ms=sum(latencies) / n,
            p95_latency_ms=latencies[p95_idx],
            total_tokens=total_tokens,
            cache_hit_rate=cache_hits / n,
            strategy_counts=strategy_counts,
            safeguard_counts=safeguard_counts,
            buffer_size=n,
            buffer_capacity=self._max_size,
        )

    def clear(self) -> None:
        """Remove all events from the buffer."""
        self._events.clear()

    def events(self) -> list[ResolutionEvent]:
        """Return a snapshot of events (for testing)."""
        return list(self._events)
