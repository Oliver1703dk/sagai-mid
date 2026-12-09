"""Hash-keyed in-memory cache for schema mappings and compiled adapters."""

from __future__ import annotations

import hashlib
import json
import logging
from dataclasses import dataclass, field

from sagai_mid.config import Settings, get_settings
from sagai_mid.llm.schemas import AdapterCode, SchemaMapping

logger = logging.getLogger(__name__)


@dataclass
class CacheEntry:
    """A single cache entry holding mapping and/or adapter artefacts.

    Uses a dataclass (not BaseModel) because ``compiled_function`` is a raw
    callable that Pydantic would try to validate.
    """

    schema_mapping: SchemaMapping | None = field(default=None)
    adapter_code: AdapterCode | None = field(default=None)
    compiled_function: object | None = field(default=None)


class MappingCache:
    """Hash-keyed in-memory cache for schema-pair artefacts.

    The cache key is ``(sha256(source_schema), sha256(target_schema))``.
    All operations are no-ops when ``settings.cache_enabled`` is ``False``.
    """

    def __init__(self, settings: Settings | None = None) -> None:
        self._settings = settings or get_settings()
        self._store: dict[tuple[str, str], CacheEntry] = {}

    # -- public API ----------------------------------------------------------

    def get(self, source_schema: dict, target_schema: dict) -> CacheEntry | None:
        """Return the cached entry for a schema pair, or ``None``."""
        if not self.enabled:
            return None
        return self._store.get(self._make_key(source_schema, target_schema))

    def put(
        self,
        source_schema: dict,
        target_schema: dict,
        *,
        schema_mapping: SchemaMapping | None = None,
        adapter_code: AdapterCode | None = None,
        compiled_function: object | None = None,
    ) -> None:
        """Store (or merge into) a cache entry for a schema pair."""
        if not self.enabled:
            return
        key = self._make_key(source_schema, target_schema)
        entry = self._store.get(key, CacheEntry())
        if schema_mapping is not None:
            entry.schema_mapping = schema_mapping
        if adapter_code is not None:
            entry.adapter_code = adapter_code
        if compiled_function is not None:
            entry.compiled_function = compiled_function
        self._store[key] = entry

    def has(self, source_schema: dict, target_schema: dict) -> bool:
        """Return ``True`` if an entry exists for the schema pair."""
        if not self.enabled:
            return False
        return self._make_key(source_schema, target_schema) in self._store

    def clear(self) -> None:
        """Remove all entries from the cache."""
        self._store.clear()

    # -- properties ----------------------------------------------------------

    @property
    def size(self) -> int:
        """Number of entries currently in the cache."""
        return len(self._store)

    @property
    def enabled(self) -> bool:
        """Whether the cache is active (from settings)."""
        return self._settings.cache_enabled

    # -- internals -----------------------------------------------------------

    @staticmethod
    def _make_key(source_schema: dict, target_schema: dict) -> tuple[str, str]:
        """Produce a stable hash pair for a (source, target) schema tuple."""
        src = hashlib.sha256(json.dumps(source_schema, sort_keys=True).encode()).hexdigest()
        tgt = hashlib.sha256(json.dumps(target_schema, sort_keys=True).encode()).hexdigest()
        return (src, tgt)
