"""Tests for sagai_mid.safeguards.fallback."""

from __future__ import annotations

import pytest

from sagai_mid.llm.schemas import (
    Mismatch,
    MismatchReport,
    MismatchSeverity,
    MismatchType,
)
from sagai_mid.safeguards.fallback import (
    FallbackTransformer,
    _set_nested_value,
)

# ---------------------------------------------------------------------------
# Fixtures (test-local, NOT in conftest)
# ---------------------------------------------------------------------------


@pytest.fixture
def full_mismatch_report() -> MismatchReport:
    """All 5 weather v1→v2 mismatches (conftest only has 3)."""
    return MismatchReport(
        source_schema_name="weather_v1",
        target_schema_name="weather_v2",
        mismatches=[
            Mismatch(
                source_path="city",
                target_path="location.name",
                mismatch_type=MismatchType.NESTING_MISMATCH,
                severity=MismatchSeverity.MEDIUM,
                description="'city' is a top-level field but maps to nested 'location.name'",
            ),
            Mismatch(
                source_path="temperature_celsius",
                target_path="measurements.temp_f",
                mismatch_type=MismatchType.UNIT_MISMATCH,
                severity=MismatchSeverity.HIGH,
                description="Temperature in Celsius (source) vs Fahrenheit (target)",
            ),
            Mismatch(
                source_path="wind_speed_kmh",
                target_path="measurements.wind_mph",
                mismatch_type=MismatchType.UNIT_MISMATCH,
                severity=MismatchSeverity.HIGH,
                description="Wind speed in kmh (source) vs mph (target)",
            ),
            Mismatch(
                source_path="humidity_percent",
                target_path="measurements.humidity",
                mismatch_type=MismatchType.TYPE_MISMATCH,
                severity=MismatchSeverity.LOW,
                description="integer (source) vs number/float (target)",
            ),
            Mismatch(
                source_path="timestamp",
                target_path="recorded_at",
                mismatch_type=MismatchType.TYPE_MISMATCH,
                severity=MismatchSeverity.MEDIUM,
                description="ISO 8601 string (source) vs epoch integer (target)",
            ),
        ],
        summary="Flat vs nested with unit and type mismatches",
        compatible=False,
    )


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


class TestFallbackTransformer:
    def test_nesting_builds_nested_structure(
        self,
        weather_v1_data: dict,
        weather_v1_schema: dict,
        weather_v2_schema: dict,
    ) -> None:
        report = MismatchReport(
            source_schema_name="v1",
            target_schema_name="v2",
            mismatches=[
                Mismatch(
                    source_path="city",
                    target_path="location.name",
                    mismatch_type=MismatchType.NESTING_MISMATCH,
                    severity=MismatchSeverity.MEDIUM,
                    description="Flat to nested",
                ),
            ],
            summary="Nesting test",
            compatible=False,
        )
        result = FallbackTransformer().transform(
            weather_v1_data, report, weather_v1_schema, weather_v2_schema
        )
        assert result.data["location"]["name"] == "Amsterdam"
        assert any("rename" in r for r in result.rules_applied)

    def test_unit_convert_celsius_to_fahrenheit(
        self,
        weather_v1_data: dict,
        weather_v1_schema: dict,
        weather_v2_schema: dict,
    ) -> None:
        report = MismatchReport(
            source_schema_name="v1",
            target_schema_name="v2",
            mismatches=[
                Mismatch(
                    source_path="temperature_celsius",
                    target_path="measurements.temp_f",
                    mismatch_type=MismatchType.UNIT_MISMATCH,
                    severity=MismatchSeverity.HIGH,
                    description="Temperature in Celsius (source) vs Fahrenheit (target)",
                ),
            ],
            summary="Unit test",
            compatible=False,
        )
        result = FallbackTransformer().transform(
            weather_v1_data, report, weather_v1_schema, weather_v2_schema
        )
        assert result.data["measurements"]["temp_f"] == 65.3

    def test_unit_convert_kmh_to_mph(
        self,
        weather_v1_data: dict,
        weather_v1_schema: dict,
        weather_v2_schema: dict,
    ) -> None:
        report = MismatchReport(
            source_schema_name="v1",
            target_schema_name="v2",
            mismatches=[
                Mismatch(
                    source_path="wind_speed_kmh",
                    target_path="measurements.wind_mph",
                    mismatch_type=MismatchType.UNIT_MISMATCH,
                    severity=MismatchSeverity.HIGH,
                    description="Wind speed in kmh (source) vs mph (target)",
                ),
            ],
            summary="Unit test",
            compatible=False,
        )
        result = FallbackTransformer().transform(
            weather_v1_data, report, weather_v1_schema, weather_v2_schema
        )
        assert result.data["measurements"]["wind_mph"] == 9.51

    def test_type_cast_int_to_float(
        self,
        weather_v1_data: dict,
        weather_v1_schema: dict,
        weather_v2_schema: dict,
    ) -> None:
        report = MismatchReport(
            source_schema_name="v1",
            target_schema_name="v2",
            mismatches=[
                Mismatch(
                    source_path="humidity_percent",
                    target_path="measurements.humidity",
                    mismatch_type=MismatchType.TYPE_MISMATCH,
                    severity=MismatchSeverity.LOW,
                    description="integer vs number",
                ),
            ],
            summary="Type cast test",
            compatible=False,
        )
        result = FallbackTransformer().transform(
            weather_v1_data, report, weather_v1_schema, weather_v2_schema
        )
        assert result.data["measurements"]["humidity"] == 72.0
        assert isinstance(result.data["measurements"]["humidity"], float)

    def test_timestamp_iso_to_epoch(
        self,
        weather_v1_data: dict,
        weather_v1_schema: dict,
        weather_v2_schema: dict,
    ) -> None:
        report = MismatchReport(
            source_schema_name="v1",
            target_schema_name="v2",
            mismatches=[
                Mismatch(
                    source_path="timestamp",
                    target_path="recorded_at",
                    mismatch_type=MismatchType.TYPE_MISMATCH,
                    severity=MismatchSeverity.MEDIUM,
                    description="ISO 8601 string to epoch integer",
                ),
            ],
            summary="Timestamp test",
            compatible=False,
        )
        result = FallbackTransformer().transform(
            weather_v1_data, report, weather_v1_schema, weather_v2_schema
        )
        assert result.data["recorded_at"] == 1782225000

    def test_unknown_unit_unresolved(
        self,
        weather_v1_schema: dict,
        weather_v2_schema: dict,
    ) -> None:
        report = MismatchReport(
            source_schema_name="v1",
            target_schema_name="v2",
            mismatches=[
                Mismatch(
                    source_path="pressure_hpa",
                    target_path="measurements.pressure_psi",
                    mismatch_type=MismatchType.UNIT_MISMATCH,
                    severity=MismatchSeverity.HIGH,
                    description="Pressure in hPa (source) vs PSI (target)",
                ),
            ],
            summary="Unknown unit",
            compatible=False,
        )
        data = {"pressure_hpa": 1013.25}
        result = FallbackTransformer().transform(data, report, weather_v1_schema, weather_v2_schema)
        assert len(result.fields_unresolved) == 1
        assert "unknown unit" in result.fields_unresolved[0]

    def test_full_weather_v1_to_v2(
        self,
        weather_v1_data: dict,
        weather_v2_data: dict,
        weather_v1_schema: dict,
        weather_v2_schema: dict,
        full_mismatch_report: MismatchReport,
    ) -> None:
        result = FallbackTransformer().transform(
            weather_v1_data, full_mismatch_report, weather_v1_schema, weather_v2_schema
        )
        assert result.data["location"]["name"] == "Amsterdam"
        assert result.data["measurements"]["temp_f"] == 65.3
        assert result.data["measurements"]["wind_mph"] == 9.51
        assert result.data["measurements"]["humidity"] == 72.0
        assert result.data["recorded_at"] == 1782225000
        assert len(result.fields_unresolved) == 0

    def test_name_rename_simple(self) -> None:
        source = {"old_name": "hello"}
        report = MismatchReport(
            source_schema_name="s",
            target_schema_name="t",
            mismatches=[
                Mismatch(
                    source_path="old_name",
                    target_path="new_name",
                    mismatch_type=MismatchType.NAME_MISMATCH,
                    severity=MismatchSeverity.LOW,
                    description="Renamed field",
                ),
            ],
            summary="Rename",
            compatible=False,
        )
        schema_s = {"type": "object", "properties": {"old_name": {"type": "string"}}}
        schema_t = {"type": "object", "properties": {"new_name": {"type": "string"}}}
        result = FallbackTransformer().transform(source, report, schema_s, schema_t)
        assert result.data["new_name"] == "hello"

    def test_similarity_matching_unmapped(
        self,
        weather_v2_schema: dict,
    ) -> None:
        """Source field not in mismatch report gets matched by difflib similarity."""
        source = {"humidity_pct": 80}
        report = MismatchReport(
            source_schema_name="s",
            target_schema_name="t",
            mismatches=[],
            summary="No mismatches",
            compatible=True,
        )
        schema_s = {"type": "object", "properties": {"humidity_pct": {"type": "integer"}}}
        # Target has "measurements.humidity" (number)
        result = FallbackTransformer().transform(source, report, schema_s, weather_v2_schema)
        # "humidity_pct" should match "measurements.humidity" via similarity
        assert "measurements" in result.data or "humidity" in str(result.data)
        assert any("similarity" in r for r in result.rules_applied)


class TestSetNestedValue:
    def test_creates_intermediates(self) -> None:
        data: dict = {}
        _set_nested_value(data, "a.b.c", 1)
        assert data == {"a": {"b": {"c": 1}}}
