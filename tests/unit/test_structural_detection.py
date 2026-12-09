"""Tests for the structural (deterministic) JSON schema diff detector."""

from __future__ import annotations

from sagai_mid.detection.structural import StructuralDetector
from sagai_mid.llm.schemas import MismatchSeverity, MismatchType


class TestStructuralDetector:
    """Unit tests for StructuralDetector — no mocking needed."""

    def setup_method(self) -> None:
        self.detector = StructuralDetector()

    # --- Trivial / empty cases ---

    def test_identical_schemas(self, weather_v1_schema: dict) -> None:
        result = self.detector.detect(weather_v1_schema, weather_v1_schema)
        assert result == []

    def test_empty_schemas(self) -> None:
        empty = {"type": "object", "properties": {}}
        result = self.detector.detect(empty, empty)
        assert result == []

    # --- FIELD_MISSING ---

    def test_field_missing(self) -> None:
        source = {
            "type": "object",
            "properties": {
                "a": {"type": "string"},
                "b": {"type": "string"},
                "c": {"type": "string"},
            },
        }
        target = {
            "type": "object",
            "properties": {
                "a": {"type": "string"},
                "b": {"type": "string"},
            },
        }
        result = self.detector.detect(source, target)
        assert len(result) == 1
        assert result[0].mismatch_type == MismatchType.FIELD_MISSING
        assert result[0].source_path == "c"
        assert result[0].target_path == ""

    def test_required_field_missing_severity_high(self) -> None:
        source = {
            "type": "object",
            "properties": {
                "a": {"type": "string"},
                "c": {"type": "string"},
            },
            "required": ["a", "c"],
        }
        target = {
            "type": "object",
            "properties": {"a": {"type": "string"}},
        }
        missing = [m for m in self.detector.detect(source, target) if m.source_path == "c"]
        assert len(missing) == 1
        assert missing[0].severity == MismatchSeverity.HIGH

    def test_optional_field_missing_severity_medium(self) -> None:
        source = {
            "type": "object",
            "properties": {
                "a": {"type": "string"},
                "c": {"type": "string"},
            },
            "required": ["a"],
        }
        target = {
            "type": "object",
            "properties": {"a": {"type": "string"}},
        }
        missing = [m for m in self.detector.detect(source, target) if m.source_path == "c"]
        assert len(missing) == 1
        assert missing[0].severity == MismatchSeverity.MEDIUM

    # --- FIELD_EXTRA ---

    def test_field_extra(self) -> None:
        source = {
            "type": "object",
            "properties": {
                "a": {"type": "string"},
                "b": {"type": "string"},
            },
        }
        target = {
            "type": "object",
            "properties": {
                "a": {"type": "string"},
                "b": {"type": "string"},
                "c": {"type": "string"},
            },
        }
        result = self.detector.detect(source, target)
        assert len(result) == 1
        assert result[0].mismatch_type == MismatchType.FIELD_EXTRA
        assert result[0].target_path == "c"
        assert result[0].source_path == ""
        assert result[0].severity == MismatchSeverity.LOW

    # --- TYPE_MISMATCH ---

    def test_type_mismatch_string_vs_integer(
        self, type_mismatch_schemas: tuple[dict, dict]
    ) -> None:
        source, target = type_mismatch_schemas
        result = self.detector.detect(source, target)
        age_mm = [m for m in result if m.source_path == "age"]
        assert len(age_mm) == 1
        assert age_mm[0].mismatch_type == MismatchType.TYPE_MISMATCH
        assert age_mm[0].severity == MismatchSeverity.HIGH  # string ↔ integer

    def test_type_mismatch_integer_vs_number(
        self, type_mismatch_schemas: tuple[dict, dict]
    ) -> None:
        source, target = type_mismatch_schemas
        result = self.detector.detect(source, target)
        score_mm = [m for m in result if m.source_path == "score"]
        assert len(score_mm) == 1
        assert score_mm[0].mismatch_type == MismatchType.TYPE_MISMATCH
        assert score_mm[0].severity == MismatchSeverity.LOW  # integer → number

    # --- NESTING_MISMATCH ---

    def test_nesting_mismatch(self, nested_vs_flat_schemas: tuple[dict, dict]) -> None:
        source, target = nested_vs_flat_schemas
        result = self.detector.detect(source, target)
        loc_mm = [m for m in result if m.source_path == "location"]
        assert len(loc_mm) == 1
        assert loc_mm[0].mismatch_type == MismatchType.NESTING_MISMATCH
        assert loc_mm[0].severity == MismatchSeverity.MEDIUM

    # --- CARDINALITY_MISMATCH ---

    def test_cardinality_mismatch(self, cardinality_mismatch_schemas: tuple[dict, dict]) -> None:
        source, target = cardinality_mismatch_schemas
        result = self.detector.detect(source, target)
        tag_mm = [m for m in result if m.source_path == "tag"]
        assert len(tag_mm) == 1
        assert tag_mm[0].mismatch_type == MismatchType.CARDINALITY_MISMATCH
        assert tag_mm[0].severity == MismatchSeverity.MEDIUM

    # --- Recursive nested comparison ---

    def test_nested_recursive(self) -> None:
        source = {
            "type": "object",
            "properties": {
                "config": {
                    "type": "object",
                    "properties": {
                        "timeout": {"type": "integer"},
                    },
                },
            },
        }
        target = {
            "type": "object",
            "properties": {
                "config": {
                    "type": "object",
                    "properties": {
                        "timeout": {"type": "integer"},
                        "retries": {"type": "integer"},
                    },
                },
            },
        }
        result = self.detector.detect(source, target)
        assert len(result) == 1
        assert result[0].mismatch_type == MismatchType.FIELD_EXTRA
        assert result[0].target_path == "config.retries"

    # --- Edge case: missing "properties" key ---

    def test_missing_properties_key(self) -> None:
        source = {"type": "object"}  # no "properties"
        target = {
            "type": "object",
            "properties": {
                "x": {"type": "string"},
                "y": {"type": "number"},
            },
        }
        result = self.detector.detect(source, target)
        assert len(result) == 2
        assert all(m.mismatch_type == MismatchType.FIELD_EXTRA for m in result)

    # --- Weather v1 → v2 (no names overlap at top level) ---

    def test_weather_v1_v2(self, weather_v1_schema: dict, weather_v2_schema: dict) -> None:
        result = self.detector.detect(weather_v1_schema, weather_v2_schema)
        missing = [m for m in result if m.mismatch_type == MismatchType.FIELD_MISSING]
        extra = [m for m in result if m.mismatch_type == MismatchType.FIELD_EXTRA]
        # v1 has 5 fields, v2 has 3 top-level fields — zero name overlap
        assert len(missing) == 5
        assert len(extra) == 3
        assert len(result) == 8
