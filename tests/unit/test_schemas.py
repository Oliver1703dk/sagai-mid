"""Unit tests for core Pydantic models in sagai_mid.llm.schemas."""

from __future__ import annotations

import json

import pytest

from sagai_mid.llm.schemas import (
    AdapterCode,
    FieldMapping,
    LLMResult,
    Mismatch,
    MismatchReport,
    MismatchSeverity,
    MismatchType,
    SchemaMapping,
    TokenUsage,
    TransformType,
)


class TestFieldMapping:
    def test_minimal_creation(self):
        fm = FieldMapping(
            source_field="name",
            target_field="full_name",
            confidence=0.8,
        )
        assert fm.source_field == "name"
        assert fm.target_field == "full_name"
        assert fm.transform_type == TransformType.NONE
        assert fm.transform_expression == ""
        assert fm.confidence == 0.8

    def test_confidence_lower_bound(self):
        fm = FieldMapping(source_field="a", target_field="b", confidence=0.0)
        assert fm.confidence == 0.0

    def test_confidence_upper_bound(self):
        fm = FieldMapping(source_field="a", target_field="b", confidence=1.0)
        assert fm.confidence == 1.0

    def test_confidence_below_zero_raises(self):
        with pytest.raises(ValueError, match="greater than or equal to 0"):
            FieldMapping(source_field="a", target_field="b", confidence=-0.1)

    def test_confidence_above_one_raises(self):
        with pytest.raises(ValueError, match="less than or equal to 1"):
            FieldMapping(source_field="a", target_field="b", confidence=1.1)

    def test_json_round_trip(self):
        fm = FieldMapping(
            source_field="temp_c",
            target_field="temp_f",
            transform_type=TransformType.UNIT_CONVERT,
            transform_expression="value * 9/5 + 32",
            confidence=0.99,
        )
        json_str = fm.model_dump_json()
        restored = FieldMapping.model_validate_json(json_str)
        assert restored == fm


class TestMismatchReport:
    def test_empty_mismatches_compatible(self):
        report = MismatchReport(
            source_schema_name="a",
            target_schema_name="b",
            mismatches=[],
            summary="Fully compatible",
            compatible=True,
        )
        assert report.compatible is True
        assert len(report.mismatches) == 0

    def test_fixture_structure(self, sample_mismatch_report: MismatchReport):
        assert sample_mismatch_report.source_schema_name == "weather_v1"
        assert len(sample_mismatch_report.mismatches) == 3
        assert sample_mismatch_report.compatible is False

        types = {m.mismatch_type for m in sample_mismatch_report.mismatches}
        assert MismatchType.UNIT_MISMATCH in types
        assert MismatchType.NESTING_MISMATCH in types

    def test_json_round_trip(self, sample_mismatch_report: MismatchReport):
        json_str = sample_mismatch_report.model_dump_json()
        restored = MismatchReport.model_validate_json(json_str)
        assert restored == sample_mismatch_report

    def test_mismatch_severity_values(self):
        m = Mismatch(
            source_path="a",
            target_path="b",
            mismatch_type=MismatchType.FIELD_MISSING,
            severity=MismatchSeverity.HIGH,
            description="test",
        )
        assert m.severity.value == "HIGH"


class TestSchemaMapping:
    def test_fixture_structure(self, sample_schema_mapping: SchemaMapping):
        assert sample_schema_mapping.source_schema_name == "weather_v1"
        assert len(sample_schema_mapping.field_mappings) == 5
        assert sample_schema_mapping.unmapped_source_fields == []

    def test_json_round_trip(self, sample_schema_mapping: SchemaMapping):
        json_str = sample_schema_mapping.model_dump_json()
        restored = SchemaMapping.model_validate_json(json_str)
        assert restored == sample_schema_mapping

    def test_json_schema_generation(self):
        """Verify the model generates a valid JSON schema (OpenAI compatibility)."""
        schema = SchemaMapping.model_json_schema()
        assert "properties" in schema
        assert "field_mappings" in schema["properties"]


class TestAdapterCode:
    def test_fixture_structure(self, sample_adapter_code: AdapterCode):
        assert sample_adapter_code.function_name == "transform_weather_v1_to_v2"
        assert "def transform_weather_v1_to_v2" in sample_adapter_code.function_code

    def test_exec_sample_code(self, sample_adapter_code: AdapterCode):
        """Execute the sample adapter function and verify it produces expected output."""
        import json

        namespace: dict = {}
        exec(sample_adapter_code.function_code, namespace)  # noqa: S102

        func = namespace[sample_adapter_code.function_name]
        result = func(json.loads(sample_adapter_code.test_input))
        assert result == json.loads(sample_adapter_code.expected_output)

    def test_json_round_trip(self, sample_adapter_code: AdapterCode):
        json_str = sample_adapter_code.model_dump_json()
        restored = AdapterCode.model_validate_json(json_str)
        assert restored == sample_adapter_code


class TestTokenUsage:
    def test_defaults_to_zero(self):
        usage = TokenUsage()
        assert usage.prompt_tokens == 0
        assert usage.completion_tokens == 0
        assert usage.total_tokens == 0

    def test_with_values(self):
        usage = TokenUsage(prompt_tokens=100, completion_tokens=50, total_tokens=150)
        assert usage.total_tokens == 150


class TestLLMResult:
    def test_with_mismatch_report(self, sample_mismatch_report: MismatchReport):
        result = LLMResult(
            parsed=sample_mismatch_report,
            model="gpt-4o-2024-08-06",
        )
        assert isinstance(result.parsed, MismatchReport)
        assert result.usage.total_tokens == 0
        assert result.refusal is None

    def test_json_round_trip(self, sample_mismatch_report: MismatchReport):
        result = LLMResult(
            parsed=sample_mismatch_report,
            usage=TokenUsage(prompt_tokens=500, completion_tokens=200, total_tokens=700),
            model="gpt-4o",
        )
        data = json.loads(result.model_dump_json())
        assert data["model"] == "gpt-4o"
        assert data["usage"]["total_tokens"] == 700
