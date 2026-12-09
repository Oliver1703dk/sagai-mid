"""Shared test fixtures for the SAGAI-MID test suite."""

from __future__ import annotations

import json
from unittest.mock import AsyncMock, MagicMock

import pytest

from sagai_mid.config import Settings
from sagai_mid.llm.client import LLMClient
from sagai_mid.llm.schemas import (
    AdapterCode,
    FieldMapping,
    Mismatch,
    MismatchReport,
    MismatchSeverity,
    MismatchType,
    SchemaMapping,
    TransformedData,
    TransformType,
)

# ---------------------------------------------------------------------------
# Settings & client
# ---------------------------------------------------------------------------


@pytest.fixture
def test_settings() -> Settings:
    return Settings(
        openai_api_key="sk-test-fake-key",  # type: ignore[arg-type]
        openai_model="gpt-4o",
        llm_temperature=0.0,
        llm_max_retries=1,
        llm_request_timeout=5.0,
        ensemble_runs=1,
        cache_enabled=False,
        log_level="DEBUG",
    )


@pytest.fixture
def llm_client(test_settings: Settings) -> LLMClient:
    return LLMClient(settings=test_settings)


# ---------------------------------------------------------------------------
# Sample schemas (weather v1 flat vs v2 nested)
# ---------------------------------------------------------------------------


@pytest.fixture
def weather_v1_schema() -> dict:
    """Flat weather schema (source)."""
    return {
        "type": "object",
        "properties": {
            "city": {"type": "string"},
            "temperature_celsius": {"type": "number"},
            "humidity_percent": {"type": "integer"},
            "wind_speed_kmh": {"type": "number"},
            "timestamp": {"type": "string", "format": "date-time"},
        },
        "required": ["city", "temperature_celsius", "humidity_percent", "wind_speed_kmh"],
    }


@pytest.fixture
def weather_v2_schema() -> dict:
    """Nested weather schema (target)."""
    return {
        "type": "object",
        "properties": {
            "location": {
                "type": "object",
                "properties": {
                    "name": {"type": "string"},
                },
            },
            "measurements": {
                "type": "object",
                "properties": {
                    "temp_f": {"type": "number"},
                    "humidity": {"type": "number"},
                    "wind_mph": {"type": "number"},
                },
            },
            "recorded_at": {"type": "integer", "description": "Unix epoch timestamp"},
        },
        "required": ["location", "measurements"],
    }


@pytest.fixture
def weather_v1_data() -> dict:
    return {
        "city": "Amsterdam",
        "temperature_celsius": 18.5,
        "humidity_percent": 72,
        "wind_speed_kmh": 15.3,
        "timestamp": "2026-06-23T14:30:00Z",
    }


@pytest.fixture
def weather_v2_data() -> dict:
    return {
        "location": {"name": "Amsterdam"},
        "measurements": {
            "temp_f": 65.3,
            "humidity": 72.0,
            "wind_mph": 9.51,
        },
        "recorded_at": 1782225000,
    }


# ---------------------------------------------------------------------------
# Sample model instances
# ---------------------------------------------------------------------------


@pytest.fixture
def sample_mismatch_report() -> MismatchReport:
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
                description="Wind speed in km/h (source) vs mph (target)",
            ),
        ],
        summary="Schemas are structurally different: flat vs nested, with unit mismatches",
        compatible=False,
    )


@pytest.fixture
def sample_schema_mapping() -> SchemaMapping:
    return SchemaMapping(
        source_schema_name="weather_v1",
        target_schema_name="weather_v2",
        field_mappings=[
            FieldMapping(
                source_field="city",
                target_field="location.name",
                transform_type=TransformType.NEST,
                transform_expression="wrap in location object",
                confidence=0.95,
            ),
            FieldMapping(
                source_field="temperature_celsius",
                target_field="measurements.temp_f",
                transform_type=TransformType.UNIT_CONVERT,
                transform_expression="value * 9/5 + 32",
                confidence=0.99,
            ),
            FieldMapping(
                source_field="humidity_percent",
                target_field="measurements.humidity",
                transform_type=TransformType.TYPE_CAST,
                transform_expression="int to float",
                confidence=0.95,
            ),
            FieldMapping(
                source_field="wind_speed_kmh",
                target_field="measurements.wind_mph",
                transform_type=TransformType.UNIT_CONVERT,
                transform_expression="value / 1.60934",
                confidence=0.99,
            ),
            FieldMapping(
                source_field="timestamp",
                target_field="recorded_at",
                transform_type=TransformType.CUSTOM,
                transform_expression="ISO 8601 string to Unix epoch integer",
                confidence=0.90,
            ),
        ],
        unmapped_source_fields=[],
        unmapped_target_fields=[],
        notes="All fields mapped. Unit conversions for temperature and wind speed.",
    )


@pytest.fixture
def sample_adapter_code() -> AdapterCode:
    return AdapterCode(
        function_name="transform_weather_v1_to_v2",
        function_code=(
            "def transform_weather_v1_to_v2(data: dict) -> dict:\n"
            "    from datetime import datetime, timezone\n"
            "    temp_c = data.get('temperature_celsius', 0.0)\n"
            "    temp_f = round(temp_c * 9 / 5 + 32, 1)\n"
            "    wind_kmh = data.get('wind_speed_kmh', 0.0)\n"
            "    wind_mph = round(wind_kmh / 1.60934, 2)\n"
            "    ts = data.get('timestamp', '')\n"
            "    if ts:\n"
            "        dt = datetime.fromisoformat(ts.replace('Z', '+00:00'))\n"
            "        epoch = int(dt.timestamp())\n"
            "    else:\n"
            "        epoch = 0\n"
            "    return {\n"
            "        'location': {'name': data.get('city', '')},\n"
            "        'measurements': {\n"
            "            'temp_f': temp_f,\n"
            "            'humidity': float(data.get('humidity_percent', 0)),\n"
            "            'wind_mph': wind_mph,\n"
            "        },\n"
            "        'recorded_at': epoch,\n"
            "    }\n"
        ),
        description="Transforms flat weather v1 data to nested weather v2 format with unit conversions",
        test_input=json.dumps(
            {
                "city": "Amsterdam",
                "temperature_celsius": 18.5,
                "humidity_percent": 72,
                "wind_speed_kmh": 15.3,
                "timestamp": "2026-06-23T14:30:00Z",
            }
        ),
        expected_output=json.dumps(
            {
                "location": {"name": "Amsterdam"},
                "measurements": {
                    "temp_f": 65.3,
                    "humidity": 72.0,
                    "wind_mph": 9.51,
                },
                "recorded_at": 1782225000,
            }
        ),
    )


@pytest.fixture
def sample_transformed_data(weather_v2_data: dict) -> TransformedData:
    return TransformedData(
        data=json.dumps(weather_v2_data),
        notes="Transformed weather v1 to v2 with unit conversions",
    )


# ---------------------------------------------------------------------------
# Mock LLM client (reused across Phase 2+ tests)
# ---------------------------------------------------------------------------


@pytest.fixture
def mock_llm_client() -> MagicMock:
    """LLMClient mock with an async ``parse`` method."""
    client = MagicMock(spec=LLMClient)
    client.parse = AsyncMock()
    return client


# ---------------------------------------------------------------------------
# Edge-case schema pairs for detection tests
# ---------------------------------------------------------------------------


@pytest.fixture
def type_mismatch_schemas() -> tuple[dict, dict]:
    """age: string vs integer, score: integer vs number."""
    source = {
        "type": "object",
        "properties": {
            "name": {"type": "string"},
            "age": {"type": "string"},
            "score": {"type": "integer"},
        },
    }
    target = {
        "type": "object",
        "properties": {
            "name": {"type": "string"},
            "age": {"type": "integer"},
            "score": {"type": "number"},
        },
    }
    return source, target


@pytest.fixture
def cardinality_mismatch_schemas() -> tuple[dict, dict]:
    """tag: string (source) vs array (target)."""
    source = {
        "type": "object",
        "properties": {
            "id": {"type": "integer"},
            "tag": {"type": "string"},
        },
    }
    target = {
        "type": "object",
        "properties": {
            "id": {"type": "integer"},
            "tag": {"type": "array", "items": {"type": "string"}},
        },
    }
    return source, target


@pytest.fixture
def nested_vs_flat_schemas() -> tuple[dict, dict]:
    """location: string (source) vs object with lat/lng (target)."""
    source = {
        "type": "object",
        "properties": {
            "id": {"type": "integer"},
            "location": {"type": "string"},
        },
    }
    target = {
        "type": "object",
        "properties": {
            "id": {"type": "integer"},
            "location": {
                "type": "object",
                "properties": {
                    "lat": {"type": "number"},
                    "lng": {"type": "number"},
                },
            },
        },
    }
    return source, target
