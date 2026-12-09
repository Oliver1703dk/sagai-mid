"""Core Pydantic models used across all SAGAI-MID modules.

These models serve dual purpose:
1. Internal data structures for the detection/resolution pipeline
2. OpenAI structured output `response_format` targets (Detection, Resolution, Codegen)

Constraints for OpenAI structured outputs compatibility:
- All enums use StrEnum for JSON serialization
- No Optional fields without explicit defaults
- Max nesting depth: 3 levels (well under the 10-level limit)
- No Decimal types
"""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, Field

# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------


class MismatchSeverity(StrEnum):
    """Severity of a detected schema mismatch."""

    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"


class MismatchType(StrEnum):
    """Category of schema mismatch."""

    FIELD_MISSING = "FIELD_MISSING"
    FIELD_EXTRA = "FIELD_EXTRA"
    TYPE_MISMATCH = "TYPE_MISMATCH"
    NAME_MISMATCH = "NAME_MISMATCH"
    UNIT_MISMATCH = "UNIT_MISMATCH"
    NESTING_MISMATCH = "NESTING_MISMATCH"
    CARDINALITY_MISMATCH = "CARDINALITY_MISMATCH"


class TransformType(StrEnum):
    """Type of field transformation to resolve a mismatch."""

    RENAME = "RENAME"
    TYPE_CAST = "TYPE_CAST"
    UNIT_CONVERT = "UNIT_CONVERT"
    FLATTEN = "FLATTEN"
    NEST = "NEST"
    AGGREGATE = "AGGREGATE"
    CUSTOM = "CUSTOM"
    NONE = "NONE"


# ---------------------------------------------------------------------------
# Detection models (output of Detection Module → LLM response_format)
# ---------------------------------------------------------------------------


class Mismatch(BaseModel):
    """A single detected mismatch between source and target schemas."""

    source_path: str = Field(
        description="JSON path in the source schema using dot notation (e.g. 'temperature', 'location.name')"
    )
    target_path: str = Field(
        description="JSON path in the target schema using dot notation (e.g. 'temp_f', 'location.name')"
    )
    mismatch_type: MismatchType
    severity: MismatchSeverity
    description: str = Field(description="Human-readable explanation of the mismatch")


class MismatchReport(BaseModel):
    """Complete mismatch analysis between two schemas. Used as LLM response_format."""

    source_schema_name: str
    target_schema_name: str
    mismatches: list[Mismatch] = Field(default_factory=list)
    summary: str = Field(description="Brief summary of overall compatibility")
    compatible: bool = Field(
        description="True only if schemas are fully compatible with no transforms needed"
    )


# ---------------------------------------------------------------------------
# Resolution models (output of Resolution Engine → LLM response_format)
# ---------------------------------------------------------------------------


class FieldMapping(BaseModel):
    """Mapping for a single field from source to target schema."""

    source_field: str
    target_field: str
    transform_type: TransformType = TransformType.NONE
    transform_expression: str = Field(
        default="",
        description="Expression or rule for the transform (e.g. 'celsius_to_fahrenheit')",
    )
    confidence: float = Field(
        ge=0.0,
        le=1.0,
        description="Confidence score for this mapping (0.0 to 1.0)",
    )


class SchemaMapping(BaseModel):
    """Complete field-level mapping between two schemas. Used as LLM response_format."""

    source_schema_name: str
    target_schema_name: str
    field_mappings: list[FieldMapping] = Field(default_factory=list)
    unmapped_source_fields: list[str] = Field(default_factory=list)
    unmapped_target_fields: list[str] = Field(default_factory=list)
    notes: str = Field(default="", description="Additional notes about the mapping")


# ---------------------------------------------------------------------------
# CODEGEN model (output of CODEGEN strategy → LLM response_format)
# ---------------------------------------------------------------------------


class AdapterCode(BaseModel):
    """Generated Python adapter function. Used as LLM response_format."""

    function_name: str = Field(description="Name of the generated Python function")
    function_code: str = Field(description="Complete Python function source code")
    description: str = Field(description="What the adapter function does")
    test_input: str = Field(
        description="JSON-encoded string of a sample input dict for self-testing"
    )
    expected_output: str = Field(
        description="JSON-encoded string of the expected output dict for the test_input"
    )


class TransformedData(BaseModel):
    """Transformed data payload returned by the DIRECT strategy LLM call."""

    data: str = Field(
        description="JSON-encoded string of the transformed data matching the target schema"
    )
    notes: str = Field(default="", description="Notes about the transformation applied")


# ---------------------------------------------------------------------------
# Internal tracking (NOT sent to LLM)
# ---------------------------------------------------------------------------


class TokenUsage(BaseModel):
    """Token consumption for a single LLM call."""

    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0


class LLMResult(BaseModel):
    """Wrapper around a parsed LLM response with metadata."""

    parsed: MismatchReport | SchemaMapping | AdapterCode | TransformedData
    usage: TokenUsage = Field(default_factory=TokenUsage)
    model: str = ""
    refusal: str | None = None
