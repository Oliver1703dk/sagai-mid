"""In-memory schema registry mapping route patterns to schema configurations."""

from __future__ import annotations

from dataclasses import dataclass, field

from sagai_mid.resolution import ResolutionStrategy


@dataclass(frozen=True)
class RouteConfig:
    """Configuration for a single proxied route."""

    source_schema: dict = field(default_factory=dict)
    target_schema: dict = field(default_factory=dict)
    source_name: str = ""
    target_name: str = ""
    strategy: ResolutionStrategy = ResolutionStrategy.DIRECT
    transform_response: bool = False  # reserved for future use


class SchemaRegistry:
    """In-memory mapping from route patterns to schema configurations.

    Two lookup modes:
    1. Exact path matching: "/api/weather" matches only that path
    2. Prefix matching: "/proxy/weather" matches "/proxy/weather/forecast"

    Priority: exact match > longest prefix match.
    """

    def __init__(self) -> None:
        self._exact: dict[str, RouteConfig] = {}
        self._prefix: dict[str, RouteConfig] = {}

    def register(self, path: str, config: RouteConfig, *, prefix: bool = False) -> None:
        """Register a route configuration for a path.

        Args:
            path: The URL path to match.
            config: Schema configuration for this route.
            prefix: If True, match any path starting with *path*.
        """
        if prefix:
            self._prefix[path] = config
        else:
            self._exact[path] = config

    def lookup(self, path: str) -> RouteConfig | None:
        """Look up configuration for *path*.

        Returns the exact match if one exists, otherwise the longest matching
        prefix, or ``None`` if no route matches.
        """
        # 1. Exact match (highest priority)
        if path in self._exact:
            return self._exact[path]

        # 2. Longest prefix match
        best: RouteConfig | None = None
        best_len = 0
        for registered_prefix, config in self._prefix.items():
            if path.startswith(registered_prefix) and len(registered_prefix) > best_len:
                best = config
                best_len = len(registered_prefix)

        return best

    @property
    def routes(self) -> dict[str, RouteConfig]:
        """Return a copy of exact routes."""
        return dict(self._exact)

    @property
    def prefix_routes(self) -> dict[str, RouteConfig]:
        """Return a copy of prefix routes."""
        return dict(self._prefix)

    def __len__(self) -> int:
        """Total number of registered routes (exact + prefix)."""
        return len(self._exact) + len(self._prefix)
