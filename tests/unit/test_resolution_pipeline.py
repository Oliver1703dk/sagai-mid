"""Tests for the resolve() pipeline (full flow with mocked LLM)."""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from sagai_mid.config import Settings
from sagai_mid.llm.schemas import (
    AdapterCode,
    LLMResult,
    MismatchReport,
    SchemaMapping,
    TokenUsage,
    TransformedData,
)
from sagai_mid.resolution import ResolutionStrategy, resolve
from sagai_mid.resolution.cache import MappingCache
from sagai_mid.resolution.codegen import CodegenError


@pytest.fixture
def cache_settings() -> Settings:
    return Settings(
        openai_api_key="sk-test",  # type: ignore[arg-type]
        cache_enabled=True,
    )


@pytest.fixture
def cache(cache_settings: Settings) -> MappingCache:
    return MappingCache(settings=cache_settings)


# ---------------------------------------------------------------------------
# DIRECT strategy
# ---------------------------------------------------------------------------


class TestDirectPipeline:
    @pytest.mark.asyncio
    async def test_cache_miss_full_flow(
        self,
        mock_llm_client: MagicMock,
        cache: MappingCache,
        weather_v1_schema: dict,
        weather_v2_schema: dict,
        weather_v1_data: dict,
        weather_v2_data: dict,
        sample_mismatch_report: MismatchReport,
        sample_schema_mapping: SchemaMapping,
        sample_transformed_data: TransformedData,
    ) -> None:
        """Cache miss: 2 LLM calls (mapping + transform)."""
        mock_llm_client.parse.side_effect = [
            LLMResult(
                parsed=sample_schema_mapping,
                usage=TokenUsage(prompt_tokens=50, completion_tokens=50, total_tokens=100),
                model="gpt-4o",
            ),
            LLMResult(
                parsed=sample_transformed_data,
                usage=TokenUsage(prompt_tokens=80, completion_tokens=80, total_tokens=160),
                model="gpt-4o",
            ),
        ]

        result = await resolve(
            weather_v1_schema,
            weather_v2_schema,
            weather_v1_data,
            sample_mismatch_report,
            ResolutionStrategy.DIRECT,
            mock_llm_client,
            cache,
        )

        assert result.transformed_data == weather_v2_data
        assert result.strategy == ResolutionStrategy.DIRECT
        assert result.cache_hit is False
        assert result.total_usage.total_tokens == 260
        assert mock_llm_client.parse.call_count == 2

    @pytest.mark.asyncio
    async def test_cache_hit_skips_mapping(
        self,
        mock_llm_client: MagicMock,
        cache: MappingCache,
        weather_v1_schema: dict,
        weather_v2_schema: dict,
        weather_v1_data: dict,
        weather_v2_data: dict,
        sample_mismatch_report: MismatchReport,
        sample_schema_mapping: SchemaMapping,
        sample_transformed_data: TransformedData,
    ) -> None:
        """Cache hit on mapping: only 1 LLM call (transform)."""
        cache.put(weather_v1_schema, weather_v2_schema, schema_mapping=sample_schema_mapping)

        mock_llm_client.parse.return_value = LLMResult(
            parsed=sample_transformed_data,
            usage=TokenUsage(prompt_tokens=80, completion_tokens=80, total_tokens=160),
            model="gpt-4o",
        )

        result = await resolve(
            weather_v1_schema,
            weather_v2_schema,
            weather_v1_data,
            sample_mismatch_report,
            ResolutionStrategy.DIRECT,
            mock_llm_client,
            cache,
        )

        assert result.transformed_data == weather_v2_data
        assert result.cache_hit is True
        assert result.total_usage.total_tokens == 160
        assert mock_llm_client.parse.call_count == 1


# ---------------------------------------------------------------------------
# CODEGEN strategy
# ---------------------------------------------------------------------------


class TestCodegenPipeline:
    @pytest.mark.asyncio
    async def test_cache_miss_full_flow(
        self,
        mock_llm_client: MagicMock,
        cache: MappingCache,
        weather_v1_schema: dict,
        weather_v2_schema: dict,
        weather_v1_data: dict,
        weather_v2_data: dict,
        sample_mismatch_report: MismatchReport,
        sample_schema_mapping: SchemaMapping,
        sample_adapter_code: AdapterCode,
    ) -> None:
        """Cache miss: 2 LLM calls (mapping + adapter)."""
        mock_llm_client.parse.side_effect = [
            LLMResult(
                parsed=sample_schema_mapping,
                usage=TokenUsage(prompt_tokens=50, completion_tokens=50, total_tokens=100),
                model="gpt-4o",
            ),
            LLMResult(
                parsed=sample_adapter_code,
                usage=TokenUsage(prompt_tokens=100, completion_tokens=100, total_tokens=200),
                model="gpt-4o",
            ),
        ]

        result = await resolve(
            weather_v1_schema,
            weather_v2_schema,
            weather_v1_data,
            sample_mismatch_report,
            ResolutionStrategy.CODEGEN,
            mock_llm_client,
            cache,
        )

        assert result.transformed_data == weather_v2_data
        assert result.strategy == ResolutionStrategy.CODEGEN
        assert result.cache_hit is False
        assert result.total_usage.total_tokens == 300
        assert mock_llm_client.parse.call_count == 2

    @pytest.mark.asyncio
    async def test_cache_hit_uses_compiled(
        self,
        mock_llm_client: MagicMock,
        cache: MappingCache,
        weather_v1_schema: dict,
        weather_v2_schema: dict,
        weather_v1_data: dict,
        weather_v2_data: dict,
        sample_mismatch_report: MismatchReport,
        sample_schema_mapping: SchemaMapping,
        sample_adapter_code: AdapterCode,
    ) -> None:
        """Cache hit with compiled function: 0 LLM calls."""
        from sagai_mid.resolution.codegen import CodegenResolver

        func = CodegenResolver.compile_adapter(sample_adapter_code)
        cache.put(
            weather_v1_schema,
            weather_v2_schema,
            schema_mapping=sample_schema_mapping,
            adapter_code=sample_adapter_code,
            compiled_function=func,
        )

        result = await resolve(
            weather_v1_schema,
            weather_v2_schema,
            weather_v1_data,
            sample_mismatch_report,
            ResolutionStrategy.CODEGEN,
            mock_llm_client,
            cache,
        )

        assert result.transformed_data == weather_v2_data
        assert result.cache_hit is True
        assert result.total_usage.total_tokens == 0
        assert mock_llm_client.parse.call_count == 0

    @pytest.mark.asyncio
    async def test_compile_error_propagates(
        self,
        mock_llm_client: MagicMock,
        cache: MappingCache,
        weather_v1_schema: dict,
        weather_v2_schema: dict,
        weather_v1_data: dict,
        sample_mismatch_report: MismatchReport,
        sample_schema_mapping: SchemaMapping,
    ) -> None:
        """Bad adapter code → CodegenError propagates."""
        bad_adapter = AdapterCode(
            function_name="broken",
            function_code="def broken(data:\n  return data",
            description="broken",
            test_input="{}",
            expected_output="{}",
        )
        mock_llm_client.parse.side_effect = [
            LLMResult(
                parsed=sample_schema_mapping,
                usage=TokenUsage(total_tokens=100),
                model="gpt-4o",
            ),
            LLMResult(
                parsed=bad_adapter,
                usage=TokenUsage(total_tokens=200),
                model="gpt-4o",
            ),
        ]

        with pytest.raises(CodegenError, match="Failed to compile"):
            await resolve(
                weather_v1_schema,
                weather_v2_schema,
                weather_v1_data,
                sample_mismatch_report,
                ResolutionStrategy.CODEGEN,
                mock_llm_client,
                cache,
            )
