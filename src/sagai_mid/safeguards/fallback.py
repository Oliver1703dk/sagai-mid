"""Deterministic rule-based fallback transformer (no LLM calls)."""

from __future__ import annotations

import logging
import re
from collections.abc import Callable
from datetime import UTC, datetime
from difflib import SequenceMatcher
from typing import Any

from pydantic import BaseModel, Field

from sagai_mid.llm.schemas import MismatchReport, MismatchType

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------


class FallbackResult(BaseModel):
    """Outcome of fallback transformation."""

    data: dict  # type: ignore[type-arg]
    rules_applied: list[str] = Field(default_factory=list)
    fields_unresolved: list[str] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Unit conversion registry
# ---------------------------------------------------------------------------

UNIT_CONVERSIONS: dict[tuple[str, str], Callable[[float], float]] = {
    ("celsius", "fahrenheit"): lambda v: round(v * 9 / 5 + 32, 1),
    ("fahrenheit", "celsius"): lambda v: round((v - 32) * 5 / 9, 1),
    ("kmh", "mph"): lambda v: round(v / 1.60934, 2),
    ("mph", "kmh"): lambda v: round(v * 1.60934, 2),
    ("meters", "feet"): lambda v: round(v * 3.28084, 2),
    ("feet", "meters"): lambda v: round(v / 3.28084, 2),
    ("kg", "lbs"): lambda v: round(v * 2.20462, 2),
    ("lbs", "kg"): lambda v: round(v / 2.20462, 2),
}


# ---------------------------------------------------------------------------
# Transformer
# ---------------------------------------------------------------------------


class FallbackTransformer:
    """Deterministic, rule-based data transformer using mismatch report as guide."""

    def transform(
        self,
        source_data: dict,
        mismatch_report: MismatchReport,
        source_schema: dict,
        target_schema: dict,
    ) -> FallbackResult:
        result: dict[str, Any] = {}
        rules_applied: list[str] = []
        fields_unresolved: list[str] = []
        consumed_source_fields: set[str] = set()

        for mm in mismatch_report.mismatches:
            src_path = mm.source_path
            tgt_path = mm.target_path

            if mm.mismatch_type in (
                MismatchType.NESTING_MISMATCH,
                MismatchType.NAME_MISMATCH,
            ):
                value = _get_value(source_data, src_path)
                if value is not None:
                    _set_nested_value(result, tgt_path, value)
                    consumed_source_fields.add(src_path.split(".")[0])
                    rules_applied.append(f"rename: {src_path} -> {tgt_path}")

            elif mm.mismatch_type == MismatchType.UNIT_MISMATCH:
                value = _get_value(source_data, src_path)
                if value is not None and isinstance(value, (int, float)):
                    unit_pair = _detect_unit_keywords(src_path, tgt_path, mm.description)
                    if unit_pair and unit_pair in UNIT_CONVERSIONS:
                        converted = UNIT_CONVERSIONS[unit_pair](float(value))
                        _set_nested_value(result, tgt_path, converted)
                        consumed_source_fields.add(src_path.split(".")[0])
                        rules_applied.append(
                            f"unit_convert({unit_pair[0]}->{unit_pair[1]}): "
                            f"{src_path} -> {tgt_path}"
                        )
                    else:
                        fields_unresolved.append(
                            f"{src_path} -> {tgt_path} (unknown unit conversion)"
                        )

            elif mm.mismatch_type == MismatchType.TYPE_MISMATCH:
                value = _get_value(source_data, src_path)
                if value is not None:
                    converted = _coerce_type(value, src_path, tgt_path, target_schema)
                    _set_nested_value(result, tgt_path, converted)
                    consumed_source_fields.add(src_path.split(".")[0])
                    rules_applied.append(f"type_cast: {src_path} -> {tgt_path}")

            elif mm.mismatch_type == MismatchType.CARDINALITY_MISMATCH:
                value = _get_value(source_data, src_path)
                if value is not None:
                    if isinstance(value, list):
                        converted = value[0] if value else ""
                    else:
                        converted = [value]
                    _set_nested_value(result, tgt_path, converted)
                    consumed_source_fields.add(src_path.split(".")[0])
                    rules_applied.append(f"cardinality: {src_path} -> {tgt_path}")

            # FIELD_MISSING / FIELD_EXTRA: skip (no source or no target)

        # Handle unconsumed source fields via similarity matching
        target_leaf_fields = _get_target_leaf_fields(target_schema)
        populated_targets = _get_populated_paths(result)

        for src_key, src_value in source_data.items():
            if src_key in consumed_source_fields:
                continue

            candidates = [f for f in target_leaf_fields if f not in populated_targets]
            match = _find_similar_field(src_key, candidates)
            if match:
                coerced = _coerce_type(src_value, src_key, match, target_schema)
                _set_nested_value(result, match, coerced)
                populated_targets.add(match)
                consumed_source_fields.add(src_key)
                rules_applied.append(f"similarity({src_key}->{match}): auto-matched")

        return FallbackResult(
            data=result,
            rules_applied=rules_applied,
            fields_unresolved=fields_unresolved,
        )


# ---------------------------------------------------------------------------
# Private helpers
# ---------------------------------------------------------------------------

_WORD_SPLIT = re.compile(r"[^a-zA-Z]+")


def _get_value(data: dict, path: str) -> Any:
    """Traverse *data* by dot-separated *path*."""
    parts = path.split(".")
    current: Any = data
    for part in parts:
        if isinstance(current, dict):
            current = current.get(part)
        else:
            return None
    return current


def _set_nested_value(data: dict, path: str, value: Any) -> None:
    """Set a value at a dot-separated *path*, creating intermediate dicts."""
    parts = path.split(".")
    current = data
    for part in parts[:-1]:
        if part not in current or not isinstance(current[part], dict):
            current[part] = {}
        current = current[part]
    current[parts[-1]] = value


def _detect_unit_keywords(
    source_path: str, target_path: str, description: str
) -> tuple[str, str] | None:
    """Extract a (source_unit, target_unit) pair from field paths and description."""
    known_units = set()
    for src_unit, tgt_unit in UNIT_CONVERSIONS:
        known_units.add(src_unit)
        known_units.add(tgt_unit)

    text = f"{source_path} {target_path} {description}".lower()
    words = set(_WORD_SPLIT.split(text))

    found: list[str] = []
    for unit in sorted(known_units):
        if unit in words or unit in text:
            found.append(unit)

    # Try each known conversion pair
    for src_u, tgt_u in UNIT_CONVERSIONS:
        if src_u in found and tgt_u in found:
            # Determine order: source_path text should contain source unit
            src_text = f"{source_path} {description}".lower()
            if src_u in src_text:
                return (src_u, tgt_u)
            return (tgt_u, src_u)

    return None


def _iso_to_epoch(value: str) -> int:
    """Convert an ISO 8601 timestamp string to Unix epoch integer."""
    ts = value.replace("Z", "+00:00")
    dt = datetime.fromisoformat(ts)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return int(dt.timestamp())


def _coerce_type(value: Any, source_path: str, target_path: str, target_schema: dict) -> Any:
    """Best-effort type coercion based on target schema or heuristics."""
    target_type = _resolve_target_type(target_path, target_schema)

    # Timestamp detection: string → integer with timestamp-like names
    if isinstance(value, str) and target_type == "integer":
        timestamp_keywords = {
            "timestamp",
            "recorded_at",
            "epoch",
            "time",
            "created_at",
            "updated_at",
        }
        all_parts = set(source_path.lower().split(".") + target_path.lower().split("."))
        if all_parts & timestamp_keywords:
            try:
                return _iso_to_epoch(value)
            except (ValueError, OSError):
                pass

    # Basic coercions
    if target_type == "number" and isinstance(value, int):
        return float(value)
    if target_type == "integer" and isinstance(value, float):
        return int(value)
    if target_type in ("number", "integer") and isinstance(value, str):
        try:
            return float(value) if target_type == "number" else int(value)
        except ValueError:
            return value

    return value


def _resolve_target_type(path: str, schema: dict) -> str | None:
    """Walk a JSON Schema to find the type of a leaf field at *path*."""
    parts = path.split(".")
    current = schema
    for part in parts:
        props = current.get("properties", {})
        if part in props:
            current = props[part]
        else:
            return None
    return current.get("type")


def _find_similar_field(name: str, candidates: list[str], threshold: float = 0.6) -> str | None:
    """Find the most similar field in *candidates* using difflib."""
    best_match: str | None = None
    best_score = 0.0

    name_lower = name.lower()
    for candidate in candidates:
        leaf = candidate.split(".")[-1]
        score = SequenceMatcher(None, name_lower, leaf.lower()).ratio()
        if score > best_score and score >= threshold:
            best_score = score
            best_match = candidate

    return best_match


def _get_target_leaf_fields(target_schema: dict, prefix: str = "") -> list[str]:
    """Walk a JSON Schema and return all leaf property paths."""
    fields: list[str] = []
    props = target_schema.get("properties", {})
    for name, prop in props.items():
        full_path = f"{prefix}.{name}" if prefix else name
        if prop.get("type") == "object" and "properties" in prop:
            fields.extend(_get_target_leaf_fields(prop, prefix=full_path))
        else:
            fields.append(full_path)
    return fields


def _get_populated_paths(data: dict, prefix: str = "") -> set[str]:
    """Return all dot-separated paths that already have values in *data*."""
    paths: set[str] = set()
    for key, value in data.items():
        full = f"{prefix}.{key}" if prefix else key
        if isinstance(value, dict):
            paths.update(_get_populated_paths(value, full))
        else:
            paths.add(full)
    return paths
