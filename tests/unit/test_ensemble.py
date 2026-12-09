"""Tests for sagai_mid.safeguards.ensemble."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest

from sagai_mid.config import Settings
from sagai_mid.llm.client import LLMClient, LLMClientError
from sagai_mid.llm.schemas import (
    FieldMapping,
    LLMResult,
    MismatchReport,
    SchemaMapping,
    TokenUsage,
    TransformType,
)
from sagai_mid.safeguards.ensemble import EnsembleVoter

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_settings(ensemble_runs: int = 3) -> Settings:
    return Settings(
        openai_api_key="sk-test",  # type: ignore[arg-type]
        ensemble_runs=ensemble_runs,
    )


def _make_mapping(
    field_pairs: list[tuple[str, str, TransformType, float]],
) -> SchemaMapping:
    return SchemaMapping(
        source_schema_name="weather_v1",
        target_schema_name="weather_v2",
        field_mappings=[
            FieldMapping(
                source_field=sf,
                target_field=tf,
                transform_type=tt,
                transform_expression=f"{sf}->{tf}",
                confidence=conf,
            )
            for sf, tf, tt, conf in field_pairs
        ],
    )


def _make_llm_result(mapping: SchemaMapping, tokens: int = 100) -> LLMResult:
    return LLMResult(
        parsed=mapping,
        usage=TokenUsage(
            prompt_tokens=tokens,
            completion_tokens=tokens,
            total_tokens=tokens * 2,
        ),
        model="gpt-4o",
    )


# Standard 3-field mapping used in most tests
STANDARD_PAIRS: list[tuple[str, str, TransformType, float]] = [
    ("city", "location.name", TransformType.NEST, 0.95),
    ("temperature_celsius", "measurements.temp_f", TransformType.UNIT_CONVERT, 0.99),
    ("wind_speed_kmh", "measurements.wind_mph", TransformType.UNIT_CONVERT, 0.98),
]


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


class TestEnsembleVoter:
    @pytest.fixture
    def mock_client(self) -> MagicMock:
        client = MagicMock(spec=LLMClient)
        client.parse = AsyncMock()
        return client

    @pytest.fixture
    def settings(self) -> Settings:
        return _make_settings(ensemble_runs=3)

    async def test_unanimous_vote(
        self,
        mock_client: MagicMock,
        settings: Settings,
        weather_v1_schema: dict,
        weather_v2_schema: dict,
        sample_mismatch_report: MismatchReport,
    ) -> None:
        mapping = _make_mapping(STANDARD_PAIRS)
        mock_client.parse.return_value = _make_llm_result(mapping)

        voter = EnsembleVoter(mock_client, settings)
        result = await voter.vote(weather_v1_schema, weather_v2_schema, sample_mismatch_report)

        assert result.runs_completed == 3
        assert len(result.schema_mapping.field_mappings) == 3
        # All consensus scores should be 1.0
        for score in result.consensus_scores.values():
            assert score == 1.0
        assert result.low_consensus_fields == []

    async def test_majority_vote_2_of_3(
        self,
        mock_client: MagicMock,
        settings: Settings,
        weather_v1_schema: dict,
        weather_v2_schema: dict,
        sample_mismatch_report: MismatchReport,
    ) -> None:
        majority_mapping = _make_mapping(STANDARD_PAIRS)
        minority_mapping = _make_mapping(
            [
                ("city", "location.city_name", TransformType.NEST, 0.80),  # different target
                ("temperature_celsius", "measurements.temp_f", TransformType.UNIT_CONVERT, 0.99),
                ("wind_speed_kmh", "measurements.wind_mph", TransformType.UNIT_CONVERT, 0.98),
            ]
        )

        mock_client.parse.side_effect = [
            _make_llm_result(majority_mapping),
            _make_llm_result(majority_mapping),
            _make_llm_result(minority_mapping),
        ]

        voter = EnsembleVoter(mock_client, settings)
        result = await voter.vote(weather_v1_schema, weather_v2_schema, sample_mismatch_report)

        # "city" -> "location.name" wins with 2/3 ≈ 0.67
        target_fields = {fm.target_field for fm in result.schema_mapping.field_mappings}
        assert "location.name" in target_fields
        assert result.consensus_scores["city->location.name"] == pytest.approx(0.67, abs=0.01)

    async def test_no_consensus_excluded(
        self,
        mock_client: MagicMock,
        settings: Settings,
        weather_v1_schema: dict,
        weather_v2_schema: dict,
        sample_mismatch_report: MismatchReport,
    ) -> None:
        """A pair appearing in only 1/3 runs doesn't make the cut."""
        m1 = _make_mapping(STANDARD_PAIRS)
        m2 = _make_mapping(STANDARD_PAIRS)
        m3 = _make_mapping(
            STANDARD_PAIRS + [("extra_field", "extra_target", TransformType.RENAME, 0.50)]
        )

        mock_client.parse.side_effect = [
            _make_llm_result(m1),
            _make_llm_result(m2),
            _make_llm_result(m3),
        ]

        voter = EnsembleVoter(mock_client, settings)
        result = await voter.vote(weather_v1_schema, weather_v2_schema, sample_mismatch_report)

        # "extra_field->extra_target" should be in low_consensus
        assert "extra_field->extra_target" in result.low_consensus_fields
        mapped_sources = {fm.source_field for fm in result.schema_mapping.field_mappings}
        assert "extra_field" not in mapped_sources

    async def test_transform_type_majority(
        self,
        mock_client: MagicMock,
        settings: Settings,
        weather_v1_schema: dict,
        weather_v2_schema: dict,
        sample_mismatch_report: MismatchReport,
    ) -> None:
        """2 say UNIT_CONVERT, 1 says RENAME → UNIT_CONVERT wins."""
        m_uc = _make_mapping(
            [
                ("temperature_celsius", "measurements.temp_f", TransformType.UNIT_CONVERT, 0.99),
            ]
        )
        m_rename = _make_mapping(
            [
                ("temperature_celsius", "measurements.temp_f", TransformType.RENAME, 0.80),
            ]
        )

        mock_client.parse.side_effect = [
            _make_llm_result(m_uc),
            _make_llm_result(m_uc),
            _make_llm_result(m_rename),
        ]

        voter = EnsembleVoter(mock_client, settings)
        result = await voter.vote(weather_v1_schema, weather_v2_schema, sample_mismatch_report)

        temp_mapping = next(
            fm
            for fm in result.schema_mapping.field_mappings
            if fm.source_field == "temperature_celsius"
        )
        assert temp_mapping.transform_type == TransformType.UNIT_CONVERT

    async def test_confidence_averaged(
        self,
        mock_client: MagicMock,
        settings: Settings,
        weather_v1_schema: dict,
        weather_v2_schema: dict,
        sample_mismatch_report: MismatchReport,
    ) -> None:
        m1 = _make_mapping([("city", "location.name", TransformType.NEST, 0.90)])
        m2 = _make_mapping([("city", "location.name", TransformType.NEST, 0.80)])
        m3 = _make_mapping([("city", "location.name", TransformType.NEST, 0.70)])

        mock_client.parse.side_effect = [
            _make_llm_result(m1),
            _make_llm_result(m2),
            _make_llm_result(m3),
        ]

        voter = EnsembleVoter(mock_client, settings)
        result = await voter.vote(weather_v1_schema, weather_v2_schema, sample_mismatch_report)

        city_mapping = result.schema_mapping.field_mappings[0]
        assert city_mapping.confidence == pytest.approx(0.80, abs=0.01)

    async def test_usage_accumulated(
        self,
        mock_client: MagicMock,
        settings: Settings,
        weather_v1_schema: dict,
        weather_v2_schema: dict,
        sample_mismatch_report: MismatchReport,
    ) -> None:
        mapping = _make_mapping(STANDARD_PAIRS)
        mock_client.parse.return_value = _make_llm_result(mapping, tokens=50)

        voter = EnsembleVoter(mock_client, settings)
        result = await voter.vote(weather_v1_schema, weather_v2_schema, sample_mismatch_report)

        assert result.total_usage.prompt_tokens == 150  # 50 * 3
        assert result.total_usage.total_tokens == 300  # 100 * 3

    async def test_custom_num_runs(
        self,
        mock_client: MagicMock,
        settings: Settings,
        weather_v1_schema: dict,
        weather_v2_schema: dict,
        sample_mismatch_report: MismatchReport,
    ) -> None:
        mapping = _make_mapping(STANDARD_PAIRS)
        mock_client.parse.return_value = _make_llm_result(mapping)

        voter = EnsembleVoter(mock_client, settings)
        result = await voter.vote(
            weather_v1_schema, weather_v2_schema, sample_mismatch_report, num_runs=5
        )

        assert result.runs_completed == 5
        assert mock_client.parse.call_count == 5

    async def test_partial_failure_still_works(
        self,
        mock_client: MagicMock,
        settings: Settings,
        weather_v1_schema: dict,
        weather_v2_schema: dict,
        sample_mismatch_report: MismatchReport,
    ) -> None:
        mapping = _make_mapping(STANDARD_PAIRS)
        mock_client.parse.side_effect = [
            _make_llm_result(mapping),
            LLMClientError("Timeout"),
            _make_llm_result(mapping),
        ]

        voter = EnsembleVoter(mock_client, settings)
        result = await voter.vote(weather_v1_schema, weather_v2_schema, sample_mismatch_report)

        assert result.runs_completed == 2
        assert len(result.schema_mapping.field_mappings) == 3

    async def test_all_runs_fail_raises(
        self,
        mock_client: MagicMock,
        settings: Settings,
        weather_v1_schema: dict,
        weather_v2_schema: dict,
        sample_mismatch_report: MismatchReport,
    ) -> None:
        mock_client.parse.side_effect = LLMClientError("API error")

        voter = EnsembleVoter(mock_client, settings)
        with pytest.raises(LLMClientError, match="Ensemble failed"):
            await voter.vote(weather_v1_schema, weather_v2_schema, sample_mismatch_report)
