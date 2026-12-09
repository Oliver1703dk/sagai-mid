"""Tests for sagai_mid.safeguards.validator."""

from __future__ import annotations

from sagai_mid.llm.schemas import FieldMapping, SchemaMapping, TransformType
from sagai_mid.safeguards.validator import validate_data, validate_mapping

# ---------------------------------------------------------------------------
# validate_data tests
# ---------------------------------------------------------------------------


class TestValidateData:
    def test_valid_data_passes(self, weather_v2_data: dict, weather_v2_schema: dict) -> None:
        result = validate_data(weather_v2_data, weather_v2_schema)
        assert result.valid is True
        assert result.errors == []

    def test_missing_required_field(self, weather_v2_schema: dict) -> None:
        data = {"measurements": {"temp_f": 65.3, "humidity": 72.0, "wind_mph": 9.51}}
        result = validate_data(data, weather_v2_schema)
        assert result.valid is False
        assert len(result.errors) >= 1
        assert any("location" in e.message for e in result.errors)

    def test_wrong_type_field(self, weather_v2_data: dict, weather_v2_schema: dict) -> None:
        data = {
            **weather_v2_data,
            "measurements": {**weather_v2_data["measurements"], "temp_f": "hot"},
        }
        result = validate_data(data, weather_v2_schema)
        assert result.valid is False
        assert len(result.errors) >= 1

    def test_multiple_errors_collected(self, weather_v2_schema: dict) -> None:
        data = {"location": "not-an-object", "measurements": "also-wrong"}
        result = validate_data(data, weather_v2_schema)
        assert result.valid is False
        assert len(result.errors) >= 2

    def test_extra_field_passes(self, weather_v2_data: dict, weather_v2_schema: dict) -> None:
        data = {**weather_v2_data, "extra_field": "hello"}
        result = validate_data(data, weather_v2_schema)
        assert result.valid is True

    def test_nested_type_error(self, weather_v2_schema: dict) -> None:
        data = {
            "location": {"name": 12345},  # should be string
            "measurements": {"temp_f": 65.3, "humidity": 72.0, "wind_mph": 9.51},
        }
        result = validate_data(data, weather_v2_schema)
        assert result.valid is False
        assert any("name" in e.path for e in result.errors)

    def test_empty_data_against_required(self, weather_v2_schema: dict) -> None:
        result = validate_data({}, weather_v2_schema)
        assert result.valid is False
        assert len(result.errors) >= 1


# ---------------------------------------------------------------------------
# validate_mapping tests
# ---------------------------------------------------------------------------


class TestValidateMapping:
    def test_mapping_valid_passes(
        self, sample_schema_mapping: SchemaMapping, weather_v2_schema: dict
    ) -> None:
        result = validate_mapping(sample_schema_mapping, weather_v2_schema)
        assert result.valid is True
        assert result.errors == []

    def test_mapping_low_confidence_warns(self, weather_v2_schema: dict) -> None:
        mapping = SchemaMapping(
            source_schema_name="src",
            target_schema_name="tgt",
            field_mappings=[
                FieldMapping(
                    source_field="city",
                    target_field="location.name",
                    transform_type=TransformType.NEST,
                    transform_expression="wrap",
                    confidence=0.3,
                ),
                FieldMapping(
                    source_field="temperature_celsius",
                    target_field="measurements.temp_f",
                    transform_type=TransformType.UNIT_CONVERT,
                    transform_expression="C to F",
                    confidence=0.95,
                ),
            ],
        )
        result = validate_mapping(mapping, weather_v2_schema)
        assert result.valid is True  # warnings don't make it invalid
        assert len(result.warnings) == 1
        assert "0.30" in result.warnings[0].message

    def test_mapping_unmapped_required_errors(self, weather_v2_schema: dict) -> None:
        mapping = SchemaMapping(
            source_schema_name="src",
            target_schema_name="tgt",
            field_mappings=[
                FieldMapping(
                    source_field="city",
                    target_field="location.name",
                    transform_type=TransformType.NEST,
                    transform_expression="wrap",
                    confidence=0.95,
                ),
            ],
            unmapped_target_fields=["measurements"],
        )
        result = validate_mapping(mapping, weather_v2_schema)
        assert result.valid is False
        assert any("measurements" in e.message for e in result.errors)
