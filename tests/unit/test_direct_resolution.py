"""Tests for the DirectResolver (LLM mocked)."""

from __future__ import annotations

import json
from unittest.mock import MagicMock

import pytest

from sagai_mid.llm.client import LLMClientError
from sagai_mid.llm.schemas import (
    LLMResult,
    MismatchReport,
    SchemaMapping,
    TokenUsage,
    TransformedData,
)
from sagai_mid.resolution.direct import DirectResolver


@pytest.fixture
def resolver(mock_llm_client: MagicMock) -> DirectResolver:
    return DirectResolver(mock_llm_client)


# ---------------------------------------------------------------------------
# generate_mapping
# ---------------------------------------------------------------------------


class TestGenerateMapping:
    @pytest.mark.asyncio
    async def test_returns_schema_mapping(
        self,
        resolver: DirectResolver,
        mock_llm_client: MagicMock,
        weather_v1_schema: dict,
        weather_v2_schema: dict,
        sample_mismatch_report: MismatchReport,
        sample_schema_mapping: SchemaMapping,
    ) -> None:
        mock_llm_client.parse.return_value = LLMResult(
            parsed=sample_schema_mapping, usage=TokenUsage(total_tokens=100), model="gpt-4o"
        )
        result = await resolver.generate_mapping(
            weather_v1_schema, weather_v2_schema, sample_mismatch_report
        )
        assert isinstance(result.parsed, SchemaMapping)
        assert result.parsed.source_schema_name == "weather_v1"

    @pytest.mark.asyncio
    async def test_calls_llm_correctly(
        self,
        resolver: DirectResolver,
        mock_llm_client: MagicMock,
        weather_v1_schema: dict,
        weather_v2_schema: dict,
        sample_mismatch_report: MismatchReport,
        sample_schema_mapping: SchemaMapping,
    ) -> None:
        mock_llm_client.parse.return_value = LLMResult(
            parsed=sample_schema_mapping, usage=TokenUsage(), model="gpt-4o"
        )
        await resolver.generate_mapping(
            weather_v1_schema, weather_v2_schema, sample_mismatch_report
        )
        mock_llm_client.parse.assert_called_once()
        call_args = mock_llm_client.parse.call_args
        assert call_args.kwargs.get("temperature") == 0.0
        assert call_args.kwargs.get("model_class") is SchemaMapping
        assert call_args.kwargs.get("system_prompt_file") == "generate_mapping.txt"

    def test_build_mapping_content_structure(
        self,
        weather_v1_schema: dict,
        weather_v2_schema: dict,
        sample_mismatch_report: MismatchReport,
    ) -> None:
        content = DirectResolver._build_mapping_content(
            weather_v1_schema, weather_v2_schema, sample_mismatch_report
        )
        parsed = json.loads(content)
        assert "source_schema" in parsed
        assert "target_schema" in parsed
        assert "mismatch_report" in parsed
        assert "source_schema_name" in parsed
        assert "target_schema_name" in parsed

    @pytest.mark.asyncio
    async def test_propagates_llm_errors(
        self,
        resolver: DirectResolver,
        mock_llm_client: MagicMock,
        weather_v1_schema: dict,
        weather_v2_schema: dict,
        sample_mismatch_report: MismatchReport,
    ) -> None:
        mock_llm_client.parse.side_effect = LLMClientError("API down")
        with pytest.raises(LLMClientError, match="API down"):
            await resolver.generate_mapping(
                weather_v1_schema, weather_v2_schema, sample_mismatch_report
            )


# ---------------------------------------------------------------------------
# transform_data
# ---------------------------------------------------------------------------


class TestTransformData:
    @pytest.mark.asyncio
    async def test_returns_transformed_data(
        self,
        resolver: DirectResolver,
        mock_llm_client: MagicMock,
        weather_v1_data: dict,
        weather_v1_schema: dict,
        weather_v2_schema: dict,
        sample_mismatch_report: MismatchReport,
        sample_schema_mapping: SchemaMapping,
        sample_transformed_data: TransformedData,
    ) -> None:
        mock_llm_client.parse.return_value = LLMResult(
            parsed=sample_transformed_data, usage=TokenUsage(total_tokens=200), model="gpt-4o"
        )
        result = await resolver.transform_data(
            weather_v1_data,
            weather_v1_schema,
            weather_v2_schema,
            sample_mismatch_report,
            sample_schema_mapping,
        )
        assert isinstance(result.parsed, TransformedData)
        parsed_data = json.loads(result.parsed.data)
        assert parsed_data["location"]["name"] == "Amsterdam"

    @pytest.mark.asyncio
    async def test_calls_llm_correctly(
        self,
        resolver: DirectResolver,
        mock_llm_client: MagicMock,
        weather_v1_data: dict,
        weather_v1_schema: dict,
        weather_v2_schema: dict,
        sample_mismatch_report: MismatchReport,
        sample_schema_mapping: SchemaMapping,
        sample_transformed_data: TransformedData,
    ) -> None:
        mock_llm_client.parse.return_value = LLMResult(
            parsed=sample_transformed_data, usage=TokenUsage(), model="gpt-4o"
        )
        await resolver.transform_data(
            weather_v1_data,
            weather_v1_schema,
            weather_v2_schema,
            sample_mismatch_report,
            sample_schema_mapping,
        )
        call_kwargs = mock_llm_client.parse.call_args
        args = call_kwargs[0] if call_kwargs[0] else []
        kwargs = call_kwargs[1] if call_kwargs[1] else {}
        model_cls = args[0] if args else kwargs.get("model_class")
        prompt_file = args[1] if len(args) > 1 else kwargs.get("system_prompt_file")
        assert model_cls is TransformedData
        assert prompt_file == "transform_data.txt"

    def test_build_transform_content_includes_source_data(
        self,
        weather_v1_data: dict,
        weather_v1_schema: dict,
        weather_v2_schema: dict,
        sample_mismatch_report: MismatchReport,
        sample_schema_mapping: SchemaMapping,
    ) -> None:
        content = DirectResolver._build_transform_content(
            weather_v1_data,
            weather_v1_schema,
            weather_v2_schema,
            sample_mismatch_report,
            sample_schema_mapping,
        )
        parsed = json.loads(content)
        assert "source_data" in parsed
        assert "schema_mapping" in parsed
        assert parsed["source_data"]["city"] == "Amsterdam"
