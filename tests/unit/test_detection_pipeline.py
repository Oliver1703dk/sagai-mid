"""Tests for the detection pipeline merge logic and full detect() function."""

from __future__ import annotations

from unittest.mock import MagicMock

from sagai_mid.detection import _merge_mismatches, detect
from sagai_mid.llm.client import LLMClientError
from sagai_mid.llm.schemas import (
    LLMResult,
    Mismatch,
    MismatchReport,
    MismatchSeverity,
    MismatchType,
)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _mm(
    source: str,
    target: str,
    kind: MismatchType,
    severity: MismatchSeverity = MismatchSeverity.MEDIUM,
) -> Mismatch:
    return Mismatch(
        source_path=source,
        target_path=target,
        mismatch_type=kind,
        severity=severity,
        description=f"{kind.value}: {source} → {target}",
    )


# ---------------------------------------------------------------------------
# _merge_mismatches
# ---------------------------------------------------------------------------


class TestMergeMismatches:
    def test_structural_missing_superseded_by_semantic(self) -> None:
        structural = [_mm("city", "", MismatchType.FIELD_MISSING)]
        semantic = [_mm("city", "location.name", MismatchType.NAME_MISMATCH)]
        result = _merge_mismatches(structural, semantic)
        assert len(result) == 1
        assert result[0].mismatch_type == MismatchType.NAME_MISMATCH
        assert result[0].target_path == "location.name"

    def test_structural_extra_superseded_by_semantic_prefix(self) -> None:
        structural = [_mm("", "location", MismatchType.FIELD_EXTRA)]
        semantic = [_mm("city", "location.name", MismatchType.NAME_MISMATCH)]
        result = _merge_mismatches(structural, semantic)
        assert len(result) == 1
        assert result[0].mismatch_type == MismatchType.NAME_MISMATCH

    def test_non_overlapping_kept(self) -> None:
        structural = [_mm("score", "score", MismatchType.TYPE_MISMATCH, MismatchSeverity.LOW)]
        semantic = [
            _mm(
                "temperature_celsius",
                "measurements.temp_f",
                MismatchType.UNIT_MISMATCH,
                MismatchSeverity.HIGH,
            )
        ]
        result = _merge_mismatches(structural, semantic)
        assert len(result) == 2
        types = {m.mismatch_type for m in result}
        assert MismatchType.TYPE_MISMATCH in types
        assert MismatchType.UNIT_MISMATCH in types

    def test_same_paths_semantic_wins(self) -> None:
        structural = [
            _mm("timestamp", "recorded_at", MismatchType.TYPE_MISMATCH, MismatchSeverity.HIGH)
        ]
        semantic = [
            _mm("timestamp", "recorded_at", MismatchType.UNIT_MISMATCH, MismatchSeverity.HIGH)
        ]
        result = _merge_mismatches(structural, semantic)
        assert len(result) == 1
        assert result[0].mismatch_type == MismatchType.UNIT_MISMATCH


# ---------------------------------------------------------------------------
# Full pipeline
# ---------------------------------------------------------------------------


class TestDetectPipeline:
    async def test_full_pipeline_weather_schemas(
        self,
        mock_llm_client: MagicMock,
        weather_v1_schema: dict,
        weather_v2_schema: dict,
    ) -> None:
        """Mock the LLM to return semantic findings; verify merge is correct."""
        semantic_report = MismatchReport(
            source_schema_name="weather_v1",
            target_schema_name="weather_v2",
            mismatches=[
                _mm("city", "location.name", MismatchType.NAME_MISMATCH),
                _mm(
                    "temperature_celsius",
                    "measurements.temp_f",
                    MismatchType.UNIT_MISMATCH,
                    MismatchSeverity.HIGH,
                ),
                _mm(
                    "humidity_percent",
                    "measurements.humidity",
                    MismatchType.NAME_MISMATCH,
                ),
                _mm(
                    "wind_speed_kmh",
                    "measurements.wind_mph",
                    MismatchType.UNIT_MISMATCH,
                    MismatchSeverity.HIGH,
                ),
                _mm(
                    "timestamp",
                    "recorded_at",
                    MismatchType.UNIT_MISMATCH,
                    MismatchSeverity.HIGH,
                ),
            ],
            summary="Multiple mismatches",
            compatible=False,
        )
        mock_llm_client.parse.return_value = LLMResult(parsed=semantic_report, model="gpt-4o")

        report = await detect(
            weather_v1_schema,
            weather_v2_schema,
            "weather_v1",
            "weather_v2",
            mock_llm_client,
        )

        assert isinstance(report, MismatchReport)
        assert report.compatible is False
        # All 5 source fields covered by semantic → 5 structural FIELD_MISSING superseded
        # All 3 target fields: location superseded (prefix match on location.name),
        #   measurements superseded (prefix match on measurements.*),
        #   recorded_at superseded (exact match)
        # So only 5 semantic mismatches should remain
        assert len(report.mismatches) == 5
        semantic_types = {m.mismatch_type for m in report.mismatches}
        assert MismatchType.FIELD_MISSING not in semantic_types
        assert MismatchType.FIELD_EXTRA not in semantic_types

    async def test_pipeline_graceful_degradation_on_llm_failure(
        self,
        mock_llm_client: MagicMock,
        weather_v1_schema: dict,
        weather_v2_schema: dict,
    ) -> None:
        """When the LLM fails, detect() returns structural-only results."""
        mock_llm_client.parse.side_effect = LLMClientError("Service unavailable")

        report = await detect(
            weather_v1_schema,
            weather_v2_schema,
            "weather_v1",
            "weather_v2",
            mock_llm_client,
        )

        assert isinstance(report, MismatchReport)
        # Structural-only: 5 FIELD_MISSING + 3 FIELD_EXTRA = 8
        assert len(report.mismatches) == 8
        assert report.compatible is False
