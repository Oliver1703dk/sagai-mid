"""Schema and mapping validation using jsonschema + confidence checks."""

from __future__ import annotations

import logging

from pydantic import BaseModel, Field

from sagai_mid.llm.schemas import SchemaMapping

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------


class ValidationIssue(BaseModel):
    """A single validation issue (named to avoid conflict with jsonschema.ValidationError)."""

    path: str
    message: str


class ValidationResult(BaseModel):
    """Outcome of validation."""

    valid: bool
    errors: list[ValidationIssue] = Field(default_factory=list)
    warnings: list[ValidationIssue] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Public functions
# ---------------------------------------------------------------------------


def validate_data(data: dict, target_schema: dict) -> ValidationResult:
    """Validate *data* against a JSON Schema using Draft 2020-12.

    Collects ALL errors (not just the first) and returns them as
    ``ValidationIssue`` instances.
    """
    from jsonschema import Draft202012Validator

    validator = Draft202012Validator(target_schema)
    errors: list[ValidationIssue] = []

    for error in validator.iter_errors(data):
        path = ".".join(str(p) for p in error.absolute_path) or "$"
        errors.append(ValidationIssue(path=path, message=error.message))

    return ValidationResult(valid=len(errors) == 0, errors=errors)


def validate_mapping(
    schema_mapping: SchemaMapping,
    target_schema: dict,
    *,
    min_confidence: float = 0.5,
) -> ValidationResult:
    """Check a ``SchemaMapping`` for quality issues.

    Errors:
        - Required target fields that are unmapped.
        - Empty ``field_mappings`` when the target schema has properties.

    Warnings:
        - Field mappings with confidence below *min_confidence*.
    """
    errors: list[ValidationIssue] = []
    warnings: list[ValidationIssue] = []

    # Low-confidence mappings → warnings
    for fm in schema_mapping.field_mappings:
        if fm.confidence < min_confidence:
            warnings.append(
                ValidationIssue(
                    path=fm.target_field,
                    message=(
                        f"Low confidence ({fm.confidence:.2f}) for mapping "
                        f"'{fm.source_field}' -> '{fm.target_field}'"
                    ),
                )
            )

    # Required target fields that are unmapped → errors
    required_fields = set(target_schema.get("required", []))
    mapped_targets = {fm.target_field for fm in schema_mapping.field_mappings}
    # Also consider nested mappings: "location.name" covers "location"
    mapped_top_level = {t.split(".")[0] for t in mapped_targets}

    unmapped_required = required_fields - mapped_targets - mapped_top_level
    # Also check explicit unmapped list
    explicitly_unmapped = set(schema_mapping.unmapped_target_fields)
    unmapped_required |= required_fields & explicitly_unmapped

    for field in sorted(unmapped_required):
        errors.append(
            ValidationIssue(
                path=field,
                message=f"Required target field '{field}' is not mapped",
            )
        )

    # Empty mappings when schema has properties → error
    target_props = target_schema.get("properties", {})
    if not schema_mapping.field_mappings and target_props:
        errors.append(
            ValidationIssue(
                path="$",
                message="No field mappings defined but target schema has properties",
            )
        )

    return ValidationResult(
        valid=len(errors) == 0,
        errors=errors,
        warnings=warnings,
    )
