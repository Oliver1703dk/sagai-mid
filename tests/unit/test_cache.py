"""Tests for the MappingCache (pure logic, no LLM)."""

from __future__ import annotations

import pytest

from sagai_mid.config import Settings
from sagai_mid.llm.schemas import AdapterCode, SchemaMapping
from sagai_mid.resolution.cache import CacheEntry, MappingCache

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


@pytest.fixture
def enabled_settings() -> Settings:
    return Settings(
        openai_api_key="sk-test",  # type: ignore[arg-type]
        cache_enabled=True,
    )


@pytest.fixture
def disabled_settings() -> Settings:
    return Settings(
        openai_api_key="sk-test",  # type: ignore[arg-type]
        cache_enabled=False,
    )


@pytest.fixture
def cache(enabled_settings: Settings) -> MappingCache:
    return MappingCache(settings=enabled_settings)


@pytest.fixture
def disabled_cache(disabled_settings: Settings) -> MappingCache:
    return MappingCache(settings=disabled_settings)


SRC = {"type": "object", "properties": {"a": {"type": "string"}}}
TGT = {"type": "object", "properties": {"b": {"type": "string"}}}
TGT_ALT = {"type": "object", "properties": {"c": {"type": "integer"}}}


# ---------------------------------------------------------------------------
# Enabled cache tests
# ---------------------------------------------------------------------------


class TestMappingCacheEnabled:
    def test_get_returns_none_on_miss(self, cache: MappingCache) -> None:
        assert cache.get(SRC, TGT) is None

    def test_put_and_get_schema_mapping(
        self, cache: MappingCache, sample_schema_mapping: SchemaMapping
    ) -> None:
        cache.put(SRC, TGT, schema_mapping=sample_schema_mapping)
        entry = cache.get(SRC, TGT)
        assert entry is not None
        assert entry.schema_mapping is sample_schema_mapping

    def test_put_and_get_adapter_code(
        self, cache: MappingCache, sample_adapter_code: AdapterCode
    ) -> None:
        cache.put(SRC, TGT, adapter_code=sample_adapter_code)
        entry = cache.get(SRC, TGT)
        assert entry is not None
        assert entry.adapter_code is sample_adapter_code

    def test_put_merges_into_existing_entry(
        self,
        cache: MappingCache,
        sample_schema_mapping: SchemaMapping,
        sample_adapter_code: AdapterCode,
    ) -> None:
        cache.put(SRC, TGT, schema_mapping=sample_schema_mapping)
        cache.put(SRC, TGT, adapter_code=sample_adapter_code)
        entry = cache.get(SRC, TGT)
        assert entry is not None
        assert entry.schema_mapping is sample_schema_mapping
        assert entry.adapter_code is sample_adapter_code

    def test_has_false_on_miss(self, cache: MappingCache) -> None:
        assert cache.has(SRC, TGT) is False

    def test_has_true_after_put(
        self, cache: MappingCache, sample_schema_mapping: SchemaMapping
    ) -> None:
        cache.put(SRC, TGT, schema_mapping=sample_schema_mapping)
        assert cache.has(SRC, TGT) is True

    def test_clear_empties_cache(
        self, cache: MappingCache, sample_schema_mapping: SchemaMapping
    ) -> None:
        cache.put(SRC, TGT, schema_mapping=sample_schema_mapping)
        assert cache.size == 1
        cache.clear()
        assert cache.size == 0
        assert cache.get(SRC, TGT) is None

    def test_different_schemas_different_keys(
        self, cache: MappingCache, sample_schema_mapping: SchemaMapping
    ) -> None:
        cache.put(SRC, TGT, schema_mapping=sample_schema_mapping)
        assert cache.get(SRC, TGT_ALT) is None
        assert cache.size == 1

    def test_schema_order_matters(
        self, cache: MappingCache, sample_schema_mapping: SchemaMapping
    ) -> None:
        cache.put(SRC, TGT, schema_mapping=sample_schema_mapping)
        assert cache.get(TGT, SRC) is None

    def test_compiled_function_cached(self, cache: MappingCache) -> None:
        def adapter(data: dict) -> dict:
            return {"result": data.get("a", "")}

        cache.put(SRC, TGT, compiled_function=adapter)
        entry = cache.get(SRC, TGT)
        assert entry is not None
        assert entry.compiled_function is adapter
        assert entry.compiled_function({"a": "hello"}) == {"result": "hello"}


# ---------------------------------------------------------------------------
# Disabled cache tests
# ---------------------------------------------------------------------------


class TestMappingCacheDisabled:
    def test_disabled_get_returns_none(
        self, disabled_cache: MappingCache, sample_schema_mapping: SchemaMapping
    ) -> None:
        disabled_cache._store[("x", "y")] = CacheEntry(schema_mapping=sample_schema_mapping)
        assert disabled_cache.get(SRC, TGT) is None

    def test_disabled_put_is_noop(
        self, disabled_cache: MappingCache, sample_schema_mapping: SchemaMapping
    ) -> None:
        disabled_cache.put(SRC, TGT, schema_mapping=sample_schema_mapping)
        assert disabled_cache.size == 0

    def test_disabled_has_returns_false(
        self, disabled_cache: MappingCache, sample_schema_mapping: SchemaMapping
    ) -> None:
        disabled_cache._store[("x", "y")] = CacheEntry(schema_mapping=sample_schema_mapping)
        assert disabled_cache.has(SRC, TGT) is False
