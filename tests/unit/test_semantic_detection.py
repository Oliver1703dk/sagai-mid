"""Tests for the LLM-powered semantic mismatch detector."""

from __future__ import annotations

import json
from unittest.mock import MagicMock

import pytest

from sagai_mid.detection.semantic import SemanticDetector
from sagai_mid.llm.client import LLMRefusalError
from sagai_mid.llm.schemas import (
    LLMResult,
    Mismatch,
    MismatchReport,
    MismatchSeverity,
    MismatchType,
    TokenUsage,
)


@pytest.fixture
def detector(mock_llm_client: MagicMock) -> SemanticDetector:
    return SemanticDetector(mock_llm_client)


@pytest.fixture
def _dummy_report() -> MismatchReport:
    return MismatchReport(
        source_schema_name="src",
        target_schema_name="tgt",
        mismatches=[],
        summary="Identical",
        compatible=True,
    )


@pytest.fixture
def _dummy_llm_result(_dummy_report: MismatchReport) -> LLMResult:
    return LLMResult(
        parsed=_dummy_report,
        usage=TokenUsage(prompt_tokens=100, completion_tokens=50, total_tokens=150),
        model="gpt-4o",
    )


class TestSemanticDetector:
    async def test_detect_returns_llm_result(
        self,
        detector: SemanticDetector,
        mock_llm_client: MagicMock,
        _dummy_llm_result: LLMResult,
        weather_v1_schema: dict,
        weather_v2_schema: dict,
    ) -> None:
        mock_llm_client.parse.return_value = _dummy_llm_result
        result = await detector.detect(
            weather_v1_schema, weather_v2_schema, "weather_v1", "weather_v2"
        )
        assert isinstance(result, LLMResult)
        assert isinstance(result.parsed, MismatchReport)

    def test_user_content_format(self, weather_v1_schema: dict, weather_v2_schema: dict) -> None:
        content = SemanticDetector._build_user_content(
            weather_v1_schema, weather_v2_schema, "weather_v1", "weather_v2"
        )
        parsed = json.loads(content)
        assert parsed["source_schema_name"] == "weather_v1"
        assert parsed["target_schema_name"] == "weather_v2"
        assert "properties" in parsed["source_schema"]
        assert "properties" in parsed["target_schema"]

    async def test_parse_called_with_correct_args(
        self,
        detector: SemanticDetector,
        mock_llm_client: MagicMock,
        _dummy_llm_result: LLMResult,
        weather_v1_schema: dict,
        weather_v2_schema: dict,
    ) -> None:
        mock_llm_client.parse.return_value = _dummy_llm_result
        await detector.detect(weather_v1_schema, weather_v2_schema, "weather_v1", "weather_v2")
        mock_llm_client.parse.assert_called_once()
        call_kwargs = mock_llm_client.parse.call_args
        assert call_kwargs.kwargs["model_class"] is MismatchReport
        assert call_kwargs.kwargs["system_prompt_file"] == "detect_mismatch.txt"
        assert call_kwargs.kwargs["temperature"] == 0.0

    async def test_detect_with_name_mismatch(
        self,
        detector: SemanticDetector,
        mock_llm_client: MagicMock,
        weather_v1_schema: dict,
        weather_v2_schema: dict,
    ) -> None:
        report = MismatchReport(
            source_schema_name="weather_v1",
            target_schema_name="weather_v2",
            mismatches=[
                Mismatch(
                    source_path="city",
                    target_path="location.name",
                    mismatch_type=MismatchType.NAME_MISMATCH,
                    severity=MismatchSeverity.MEDIUM,
                    description="city maps to location.name",
                ),
            ],
            summary="Name mismatch",
            compatible=False,
        )
        mock_llm_client.parse.return_value = LLMResult(parsed=report, model="gpt-4o")
        result = await detector.detect(
            weather_v1_schema, weather_v2_schema, "weather_v1", "weather_v2"
        )
        assert len(result.parsed.mismatches) == 1
        assert result.parsed.mismatches[0].source_path == "city"
        assert result.parsed.mismatches[0].target_path == "location.name"

    async def test_detect_with_unit_mismatch(
        self,
        detector: SemanticDetector,
        mock_llm_client: MagicMock,
        weather_v1_schema: dict,
        weather_v2_schema: dict,
    ) -> None:
        report = MismatchReport(
            source_schema_name="weather_v1",
            target_schema_name="weather_v2",
            mismatches=[
                Mismatch(
                    source_path="temperature_celsius",
                    target_path="measurements.temp_f",
                    mismatch_type=MismatchType.UNIT_MISMATCH,
                    severity=MismatchSeverity.HIGH,
                    description="Celsius vs Fahrenheit",
                ),
            ],
            summary="Unit mismatch",
            compatible=False,
        )
        mock_llm_client.parse.return_value = LLMResult(parsed=report, model="gpt-4o")
        result = await detector.detect(
            weather_v1_schema, weather_v2_schema, "weather_v1", "weather_v2"
        )
        mm = result.parsed.mismatches[0]
        assert mm.mismatch_type == MismatchType.UNIT_MISMATCH
        assert mm.severity == MismatchSeverity.HIGH

    async def test_detect_propagates_llm_errors(
        self,
        detector: SemanticDetector,
        mock_llm_client: MagicMock,
        weather_v1_schema: dict,
        weather_v2_schema: dict,
    ) -> None:
        mock_llm_client.parse.side_effect = LLMRefusalError("I can't do that")
        with pytest.raises(LLMRefusalError, match="I can't do that"):
            await detector.detect(weather_v1_schema, weather_v2_schema, "weather_v1", "weather_v2")
