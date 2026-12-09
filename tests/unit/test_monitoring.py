"""Tests for the monitoring / metrics collector."""

from __future__ import annotations

import dataclasses
from datetime import UTC, datetime

import pytest

from sagai_mid.monitoring.metrics import MetricsCollector, ResolutionEvent

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _event(
    *,
    route: str = "/target",
    strategy: str = "DIRECT",
    cache_hit: bool = False,
    safeguard_method: str | None = "PASS_THROUGH",
    latency_ms: float = 100.0,
    token_count: int = 50,
    error: str | None = None,
) -> ResolutionEvent:
    return ResolutionEvent(
        route=route,
        strategy=strategy,
        cache_hit=cache_hit,
        safeguard_method=safeguard_method,
        latency_ms=latency_ms,
        token_count=token_count,
        error=error,
        timestamp=datetime.now(tz=UTC),
    )


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


def test_record_single_event() -> None:
    c = MetricsCollector()
    c.record(_event())
    assert len(c.events()) == 1


def test_record_multiple_events() -> None:
    c = MetricsCollector()
    for _ in range(5):
        c.record(_event())
    assert len(c.events()) == 5


def test_buffer_bounded() -> None:
    c = MetricsCollector(max_size=3)
    for i in range(5):
        c.record(_event(latency_ms=float(i)))
    evts = c.events()
    assert len(evts) == 3
    # Oldest (0, 1) evicted; remaining are 2, 3, 4
    assert [e.latency_ms for e in evts] == [2.0, 3.0, 4.0]


def test_summary_empty() -> None:
    s = MetricsCollector().summary()
    assert s.total_requests == 0
    assert s.mean_latency_ms == 0.0
    assert s.p95_latency_ms == 0.0
    assert s.error_rate == 0.0
    assert s.cache_hit_rate == 0.0
    assert s.total_tokens == 0


def test_summary_single() -> None:
    c = MetricsCollector()
    c.record(_event(latency_ms=42.0, token_count=100))
    s = c.summary()
    assert s.total_requests == 1
    assert s.mean_latency_ms == 42.0
    assert s.p95_latency_ms == 42.0
    assert s.total_tokens == 100


def test_summary_multiple() -> None:
    c = MetricsCollector()
    c.record(_event(latency_ms=10.0, token_count=50))
    c.record(_event(latency_ms=30.0, token_count=150))
    s = c.summary()
    assert s.total_requests == 2
    assert s.mean_latency_ms == 20.0
    assert s.total_tokens == 200


def test_summary_error_rate() -> None:
    c = MetricsCollector()
    c.record(_event())
    c.record(_event())
    c.record(_event(error="pipeline_failed"))
    s = c.summary()
    assert s.error_count == 1
    assert abs(s.error_rate - 1 / 3) < 1e-9


def test_summary_cache_hit_rate() -> None:
    c = MetricsCollector()
    c.record(_event(cache_hit=False))
    c.record(_event(cache_hit=False))
    c.record(_event(cache_hit=True))
    s = c.summary()
    assert abs(s.cache_hit_rate - 1 / 3) < 1e-9


def test_summary_strategy_counts() -> None:
    c = MetricsCollector()
    c.record(_event(strategy="DIRECT"))
    c.record(_event(strategy="DIRECT"))
    c.record(_event(strategy="CODEGEN"))
    s = c.summary()
    assert s.strategy_counts == {"DIRECT": 2, "CODEGEN": 1}


def test_summary_safeguard_counts() -> None:
    c = MetricsCollector()
    c.record(_event(safeguard_method="PASS_THROUGH"))
    c.record(_event(safeguard_method="ENSEMBLE"))
    c.record(_event(safeguard_method="FALLBACK"))
    c.record(_event(safeguard_method="PASS_THROUGH"))
    s = c.summary()
    assert s.safeguard_counts == {"PASS_THROUGH": 2, "ENSEMBLE": 1, "FALLBACK": 1}


def test_summary_p95_latency() -> None:
    c = MetricsCollector()
    # 20 events with latencies 1..20
    for i in range(1, 21):
        c.record(_event(latency_ms=float(i)))
    s = c.summary()
    # p95 of [1..20]: ceil(0.95 * 20) - 1 = 18 (0-indexed) → value 19.0
    assert s.p95_latency_ms == 19.0


def test_clear() -> None:
    c = MetricsCollector()
    c.record(_event())
    c.record(_event())
    c.clear()
    assert len(c.events()) == 0
    assert c.summary().total_requests == 0


def test_event_is_frozen() -> None:
    e = _event()
    with pytest.raises(dataclasses.FrozenInstanceError):
        e.route = "/other"  # type: ignore[misc]


def test_collector_default_capacity() -> None:
    c = MetricsCollector()
    assert c.summary().buffer_capacity == 1000


def test_summary_model_serializable() -> None:
    c = MetricsCollector()
    c.record(_event())
    d = c.summary().model_dump()
    assert isinstance(d, dict)
    assert d["total_requests"] == 1
    assert "strategy_counts" in d
