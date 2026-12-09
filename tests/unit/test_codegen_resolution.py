"""Tests for the CodegenResolver (LLM mocked for generation, pure logic for compile/execute)."""

from __future__ import annotations

import json
from unittest.mock import MagicMock

import pytest

from sagai_mid.llm.client import LLMClientError
from sagai_mid.llm.schemas import AdapterCode, LLMResult, SchemaMapping, TokenUsage
from sagai_mid.resolution.codegen import CodegenError, CodegenResolver


@pytest.fixture
def resolver(mock_llm_client: MagicMock) -> CodegenResolver:
    return CodegenResolver(mock_llm_client)


# ---------------------------------------------------------------------------
# TestCodegenResolver (LLM mock)
# ---------------------------------------------------------------------------


class TestCodegenResolver:
    @pytest.mark.asyncio
    async def test_generate_adapter_returns_adapter_code(
        self,
        resolver: CodegenResolver,
        mock_llm_client: MagicMock,
        weather_v1_schema: dict,
        weather_v2_schema: dict,
        sample_schema_mapping: SchemaMapping,
        sample_adapter_code: AdapterCode,
    ) -> None:
        mock_llm_client.parse.return_value = LLMResult(
            parsed=sample_adapter_code, usage=TokenUsage(total_tokens=300), model="gpt-4o"
        )
        result = await resolver.generate_adapter(
            weather_v1_schema, weather_v2_schema, sample_schema_mapping
        )
        assert isinstance(result.parsed, AdapterCode)
        assert result.parsed.function_name == "transform_weather_v1_to_v2"

    @pytest.mark.asyncio
    async def test_generate_adapter_calls_llm_correctly(
        self,
        resolver: CodegenResolver,
        mock_llm_client: MagicMock,
        weather_v1_schema: dict,
        weather_v2_schema: dict,
        sample_schema_mapping: SchemaMapping,
        sample_adapter_code: AdapterCode,
    ) -> None:
        mock_llm_client.parse.return_value = LLMResult(
            parsed=sample_adapter_code, usage=TokenUsage(), model="gpt-4o"
        )
        await resolver.generate_adapter(weather_v1_schema, weather_v2_schema, sample_schema_mapping)
        call_kwargs = mock_llm_client.parse.call_args
        args = call_kwargs[0] if call_kwargs[0] else []
        kwargs = call_kwargs[1] if call_kwargs[1] else {}
        model_cls = args[0] if args else kwargs.get("model_class")
        prompt_file = args[1] if len(args) > 1 else kwargs.get("system_prompt_file")
        assert model_cls is AdapterCode
        assert prompt_file == "generate_adapter.txt"

    def test_build_adapter_content_structure(
        self,
        weather_v1_schema: dict,
        weather_v2_schema: dict,
        sample_schema_mapping: SchemaMapping,
    ) -> None:
        content = CodegenResolver._build_adapter_content(
            weather_v1_schema, weather_v2_schema, sample_schema_mapping
        )
        parsed = json.loads(content)
        assert "source_schema" in parsed
        assert "target_schema" in parsed
        assert "schema_mapping" in parsed
        assert "source_schema_name" in parsed

    @pytest.mark.asyncio
    async def test_generate_adapter_propagates_llm_errors(
        self,
        resolver: CodegenResolver,
        mock_llm_client: MagicMock,
        weather_v1_schema: dict,
        weather_v2_schema: dict,
        sample_schema_mapping: SchemaMapping,
    ) -> None:
        mock_llm_client.parse.side_effect = LLMClientError("API down")
        with pytest.raises(LLMClientError, match="API down"):
            await resolver.generate_adapter(
                weather_v1_schema, weather_v2_schema, sample_schema_mapping
            )


# ---------------------------------------------------------------------------
# TestCompileAdapter (no LLM, pure logic)
# ---------------------------------------------------------------------------


class TestCompileAdapter:
    def test_compile_valid_adapter(self, sample_adapter_code: AdapterCode) -> None:
        func = CodegenResolver.compile_adapter(sample_adapter_code)
        assert callable(func)

    def test_compile_syntax_error_raises(self) -> None:
        bad = AdapterCode(
            function_name="broken",
            function_code="def broken(data:\n  return data",
            description="broken",
            test_input="{}",
            expected_output="{}",
        )
        with pytest.raises(CodegenError, match="Failed to compile"):
            CodegenResolver.compile_adapter(bad)

    def test_compile_missing_function_raises(self) -> None:
        wrong_name = AdapterCode(
            function_name="does_not_exist",
            function_code="def actual_name(data):\n    return data\n",
            description="wrong name",
            test_input="{}",
            expected_output="{}",
        )
        with pytest.raises(CodegenError, match="not found"):
            CodegenResolver.compile_adapter(wrong_name)


# ---------------------------------------------------------------------------
# TestExecuteAdapter (no LLM, pure logic)
# ---------------------------------------------------------------------------


class TestExecuteAdapter:
    def test_execute_produces_correct_output(
        self, sample_adapter_code: AdapterCode, weather_v1_data: dict, weather_v2_data: dict
    ) -> None:
        func = CodegenResolver.compile_adapter(sample_adapter_code)
        result = CodegenResolver.execute_adapter(func, weather_v1_data)
        assert result == weather_v2_data

    def test_execute_runtime_error_raises(self) -> None:
        def bad_func(data: dict) -> dict:
            return {"x": 1 / 0}

        with pytest.raises(CodegenError, match="raised an error"):
            CodegenResolver.execute_adapter(bad_func, {})

    def test_execute_non_dict_return_raises(self) -> None:
        def list_func(data: dict) -> list:
            return [1, 2, 3]

        with pytest.raises(CodegenError, match="expected dict"):
            CodegenResolver.execute_adapter(list_func, {})


# ---------------------------------------------------------------------------
# TestValidateAdapter (no LLM)
# ---------------------------------------------------------------------------


class TestValidateAdapter:
    def test_validate_passes_correct_adapter(self, sample_adapter_code: AdapterCode) -> None:
        assert CodegenResolver.validate_adapter(sample_adapter_code) is True

    def test_validate_fails_wrong_output(self, sample_adapter_code: AdapterCode) -> None:
        wrong = sample_adapter_code.model_copy(update={"expected_output": '{"wrong": "output"}'})
        assert CodegenResolver.validate_adapter(wrong) is False
