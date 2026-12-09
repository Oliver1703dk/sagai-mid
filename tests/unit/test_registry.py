"""Tests for the schema registry."""

from __future__ import annotations

import pytest

from sagai_mid.middleware.registry import RouteConfig, SchemaRegistry


@pytest.fixture
def registry() -> SchemaRegistry:
    return SchemaRegistry()


@pytest.fixture
def sample_config() -> RouteConfig:
    return RouteConfig(
        source_schema={"type": "object"},
        target_schema={"type": "object"},
        source_name="src",
        target_name="tgt",
    )


# -----------------------------------------------------------------------
# Exact matching
# -----------------------------------------------------------------------


def test_register_and_lookup_exact(registry: SchemaRegistry, sample_config: RouteConfig) -> None:
    registry.register("/api/weather", sample_config)
    assert registry.lookup("/api/weather") is sample_config


def test_lookup_unknown_path_returns_none(registry: SchemaRegistry) -> None:
    assert registry.lookup("/api/weather") is None


# -----------------------------------------------------------------------
# Prefix matching
# -----------------------------------------------------------------------


def test_register_prefix_and_lookup(registry: SchemaRegistry, sample_config: RouteConfig) -> None:
    registry.register("/proxy/weather", sample_config, prefix=True)
    assert registry.lookup("/proxy/weather/forecast") is sample_config
    assert registry.lookup("/proxy/weather") is sample_config


def test_prefix_does_not_match_unrelated(
    registry: SchemaRegistry, sample_config: RouteConfig
) -> None:
    registry.register("/api/v1", sample_config, prefix=True)
    assert registry.lookup("/api/v2/foo") is None


# -----------------------------------------------------------------------
# Priority
# -----------------------------------------------------------------------


def test_exact_takes_priority_over_prefix(registry: SchemaRegistry) -> None:
    prefix_config = RouteConfig(source_name="prefix")
    exact_config = RouteConfig(source_name="exact")
    registry.register("/api/weather", prefix_config, prefix=True)
    registry.register("/api/weather", exact_config)
    assert registry.lookup("/api/weather") is exact_config


def test_longest_prefix_wins(registry: SchemaRegistry) -> None:
    short_config = RouteConfig(source_name="short")
    long_config = RouteConfig(source_name="long")
    registry.register("/proxy", short_config, prefix=True)
    registry.register("/proxy/weather", long_config, prefix=True)
    assert registry.lookup("/proxy/weather/forecast") is long_config


# -----------------------------------------------------------------------
# Properties and meta
# -----------------------------------------------------------------------


def test_len_counts_all_routes(registry: SchemaRegistry, sample_config: RouteConfig) -> None:
    registry.register("/exact", sample_config)
    registry.register("/prefix", sample_config, prefix=True)
    assert len(registry) == 2


def test_routes_property_returns_copy(registry: SchemaRegistry, sample_config: RouteConfig) -> None:
    registry.register("/api/weather", sample_config)
    routes = registry.routes
    routes["/injected"] = sample_config
    assert "/injected" not in registry.routes


def test_route_config_frozen(sample_config: RouteConfig) -> None:
    with pytest.raises(AttributeError):
        sample_config.source_name = "changed"  # type: ignore[misc]
