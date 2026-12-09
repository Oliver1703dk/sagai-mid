"""Tests for sagai_mid.safeguards (pipeline)."""

from __future__ import annotations

import json
from unittest.mock import AsyncMock, MagicMock

from sagai_mid.config import Settings
from sagai_mid.llm.client import LLMClient, LLMClientError
from sagai_mid.llm.schemas import (
    FieldMapping,
    LLMResult,
    MismatchReport,
    SchemaMapping,
    TokenUsage,
    TransformedData,
    TransformType,
)
from sagai_mid.safeguards import SafeguardMethod, safeguard

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_settings() -> Settings:
    return Settings(
        openai_api_key="sk-test",  # type: ignore[arg-type]
        ensemble_runs=3,
    )


def _make_mock_client() -> MagicMock:
    client = MagicMock(spec=LLMClient)
    client.parse = AsyncMock()
    return client


def _mapping_result(mapping: SchemaMapping, tokens: int = 50) -> LLMResult:
    return LLMResult(
        parsed=mapping,
        usage=TokenUsage(prompt_tokens=tokens, completion_tokens=tokens, total_tokens=tokens * 2),
        model="gpt-4o",
    )


def _transform_result(data: dict, tokens: int = 50) -> LLMResult:
    return LLMResult(
        parsed=TransformedData(data=json.dumps(data), notes="transformed"),
        usage=TokenUsage(prompt_tokens=tokens, completion_tokens=tokens, total_tokens=tokens * 2),
        model="gpt-4o",
    )


SAMPLE_MAPPING = SchemaMapping(
    source_schema_name="weather_v1",
    target_schema_name="weather_v2",
    field_mappings=[
        FieldMapping(
            source_field="city",
            target_field="location.name",
            transform_type=TransformType.NEST,
            transform_expression="wrap",
            confidence=0.95,
        ),
        FieldMapping(
            source_field="temperature_celsius",
            target_field="measurements.temp_f",
            transform_type=TransformType.UNIT_CONVERT,
            transform_expression="C->F",
            confidence=0.99,
        ),
    ],
)

LOW_CONFIDENCE_MAPPING = SchemaMapping(
    source_schema_name="weather_v1",
    target_schema_name="weather_v2",
    field_mappings=[
        FieldMapping(
            source_field="city",
            target_field="location.name",
            transform_type=TransformType.NEST,
            transform_expression="wrap",
            confidence=0.95,
        ),
        FieldMapping(
            source_field="temperature_celsius",
            target_field="measurements.temp_f",
            transform_type=TransformType.UNIT_CONVERT,
            transform_expression="C->F",
            confidence=0.4,  # below threshold (0.7)
        ),
    ],
)

HIGH_CONFIDENCE_MAPPING = SchemaMapping(
    source_schema_name="weather_v1",
    target_schema_name="weather_v2",
    field_mappings=[
        FieldMapping(
            source_field="city",
            target_field="location.name",
            transform_type=TransformType.NEST,
            transform_expression="wrap",
            confidence=0.95,
        ),
        FieldMapping(
            source_field="temperature_celsius",
            target_field="measurements.temp_f",
            transform_type=TransformType.UNIT_CONVERT,
            transform_expression="C->F",
            confidence=0.99,
        ),
    ],
)


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


class TestSafeguardPipeline:
    async def test_valid_data_passes_through(
        self,
        weather_v2_data: dict,
        weather_v1_data: dict,
        weather_v1_schema: dict,
        weather_v2_schema: dict,
        sample_mismatch_report: MismatchReport,
    ) -> None:
        mock_client = _make_mock_client()
        result = await safeguard(
            weather_v2_data,
            weather_v1_data,
            weather_v1_schema,
            weather_v2_schema,
            sample_mismatch_report,
            mock_client,
            _make_settings(),
        )

        assert result.method == SafeguardMethod.PASS_THROUGH
        assert result.validation_result.valid is True
        assert mock_client.parse.call_count == 0  # no LLM calls

    async def test_invalid_triggers_ensemble(
        self,
        weather_v1_data: dict,
        weather_v2_data: dict,
        weather_v1_schema: dict,
        weather_v2_schema: dict,
        sample_mismatch_report: MismatchReport,
    ) -> None:
        mock_client = _make_mock_client()

        # Ensemble calls (3 mapping + 1 transform)
        mock_client.parse.side_effect = [
            # 3 ensemble mapping calls
            _mapping_result(SAMPLE_MAPPING),
            _mapping_result(SAMPLE_MAPPING),
            _mapping_result(SAMPLE_MAPPING),
            # 1 transform call → valid v2 data
            _transform_result(weather_v2_data),
        ]

        invalid_data = {"bad": "data"}  # will fail validation
        result = await safeguard(
            invalid_data,
            weather_v1_data,
            weather_v1_schema,
            weather_v2_schema,
            sample_mismatch_report,
            mock_client,
            _make_settings(),
        )

        assert result.method == SafeguardMethod.ENSEMBLE
        assert result.validation_result.valid is True
        assert result.ensemble_result is not None

    async def test_ensemble_fails_triggers_fallback(
        self,
        weather_v1_data: dict,
        weather_v1_schema: dict,
        weather_v2_schema: dict,
        sample_mismatch_report: MismatchReport,
    ) -> None:
        mock_client = _make_mock_client()

        # Ensemble produces valid mapping, but transform produces invalid data
        mock_client.parse.side_effect = [
            _mapping_result(SAMPLE_MAPPING),
            _mapping_result(SAMPLE_MAPPING),
            _mapping_result(SAMPLE_MAPPING),
            _transform_result({"still": "invalid"}),  # doesn't match v2 schema
        ]

        invalid_data = {"bad": "data"}
        result = await safeguard(
            invalid_data,
            weather_v1_data,
            weather_v1_schema,
            weather_v2_schema,
            sample_mismatch_report,
            mock_client,
            _make_settings(),
        )

        assert result.method == SafeguardMethod.FALLBACK
        assert result.fallback_result is not None

    async def test_ensemble_error_skips_to_fallback(
        self,
        weather_v1_data: dict,
        weather_v1_schema: dict,
        weather_v2_schema: dict,
        sample_mismatch_report: MismatchReport,
    ) -> None:
        mock_client = _make_mock_client()
        mock_client.parse.side_effect = LLMClientError("API is down")

        invalid_data = {"bad": "data"}
        result = await safeguard(
            invalid_data,
            weather_v1_data,
            weather_v1_schema,
            weather_v2_schema,
            sample_mismatch_report,
            mock_client,
            _make_settings(),
        )

        assert result.method == SafeguardMethod.FALLBACK
        assert result.ensemble_result is None
        assert result.fallback_result is not None

    async def test_usage_tracked(
        self,
        weather_v1_data: dict,
        weather_v2_data: dict,
        weather_v1_schema: dict,
        weather_v2_schema: dict,
        sample_mismatch_report: MismatchReport,
    ) -> None:
        mock_client = _make_mock_client()
        mock_client.parse.side_effect = [
            _mapping_result(SAMPLE_MAPPING, tokens=100),
            _mapping_result(SAMPLE_MAPPING, tokens=100),
            _mapping_result(SAMPLE_MAPPING, tokens=100),
            _transform_result(weather_v2_data, tokens=200),
        ]

        invalid_data = {"bad": "data"}
        result = await safeguard(
            invalid_data,
            weather_v1_data,
            weather_v1_schema,
            weather_v2_schema,
            sample_mismatch_report,
            mock_client,
            _make_settings(),
        )

        # 3 ensemble * 200 + 1 transform * 400 = 1000
        assert result.total_usage.total_tokens == 1000

    async def test_fallback_returns_even_if_invalid(
        self,
        weather_v1_data: dict,
        weather_v1_schema: dict,
        weather_v2_schema: dict,
    ) -> None:
        """Fallback always returns FALLBACK even if its output doesn't validate."""
        mock_client = _make_mock_client()
        mock_client.parse.side_effect = LLMClientError("API down")

        # Mismatch report with no useful info → fallback output will likely be incomplete
        empty_report = MismatchReport(
            source_schema_name="v1",
            target_schema_name="v2",
            mismatches=[],
            summary="Empty",
            compatible=True,
        )

        result = await safeguard(
            {"bad": "data"},
            weather_v1_data,
            weather_v1_schema,
            weather_v2_schema,
            empty_report,
            mock_client,
            _make_settings(),
        )

        assert result.method == SafeguardMethod.FALLBACK
        # The fallback output may not be valid, but it's still returned
        assert result.data is not None

    async def test_low_confidence_triggers_ensemble(
        self,
        weather_v2_data: dict,
        weather_v1_data: dict,
        weather_v1_schema: dict,
        weather_v2_schema: dict,
        sample_mismatch_report: MismatchReport,
    ) -> None:
        """Structurally valid data + low confidence mapping → ENSEMBLE (Fix 4)."""
        mock_client = _make_mock_client()

        # Ensemble calls (3 mapping + 1 transform)
        mock_client.parse.side_effect = [
            _mapping_result(SAMPLE_MAPPING),
            _mapping_result(SAMPLE_MAPPING),
            _mapping_result(SAMPLE_MAPPING),
            _transform_result(weather_v2_data),
        ]

        result = await safeguard(
            weather_v2_data,  # structurally valid against v2 schema
            weather_v1_data,
            weather_v1_schema,
            weather_v2_schema,
            sample_mismatch_report,
            mock_client,
            _make_settings(),
            schema_mapping=LOW_CONFIDENCE_MAPPING,
        )

        assert result.method == SafeguardMethod.ENSEMBLE
        assert mock_client.parse.call_count > 0  # LLM was called

    async def test_high_confidence_passes_through(
        self,
        weather_v2_data: dict,
        weather_v1_data: dict,
        weather_v1_schema: dict,
        weather_v2_schema: dict,
        sample_mismatch_report: MismatchReport,
    ) -> None:
        """Structurally valid data + high confidence mapping → PASS_THROUGH (Fix 4)."""
        mock_client = _make_mock_client()

        result = await safeguard(
            weather_v2_data,  # structurally valid against v2 schema
            weather_v1_data,
            weather_v1_schema,
            weather_v2_schema,
            sample_mismatch_report,
            mock_client,
            _make_settings(),
            schema_mapping=HIGH_CONFIDENCE_MAPPING,
        )

        assert result.method == SafeguardMethod.PASS_THROUGH
        assert result.validation_result.valid is True
        assert mock_client.parse.call_count == 0  # no LLM calls
