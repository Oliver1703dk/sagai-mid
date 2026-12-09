"""Structural (deterministic) JSON schema diff detector.

Compares two JSON schemas by walking their ``properties`` dicts recursively.
Detects: FIELD_MISSING, FIELD_EXTRA, TYPE_MISMATCH, NESTING_MISMATCH,
CARDINALITY_MISMATCH.  Does NOT detect NAME_MISMATCH or UNIT_MISMATCH —
those require the LLM-powered SemanticDetector.

Known limitations:
- ``$ref``, ``allOf``, ``anyOf`` are not resolved — schemas must be
  self-contained.
"""

from __future__ import annotations

from sagai_mid.llm.schemas import Mismatch, MismatchSeverity, MismatchType


def _normalize_type(type_value: str | list[str] | None, props: dict | None = None) -> str | None:
    """Normalize a JSON Schema ``type`` value to a single string.

    - Lists like ``["string", "null"]`` → ``"string"`` (null is filtered).
    - Missing ``type`` key: infer ``"object"`` if ``properties`` exists,
      otherwise ``None`` (skip comparison).
    """
    if type_value is None:
        return "object" if props else None
    if isinstance(type_value, list):
        non_null = [t for t in type_value if t != "null"]
        return non_null[0] if non_null else None
    return type_value


def _classify_type_severity(source_type: str, target_type: str) -> MismatchSeverity:
    """Return severity for a scalar type mismatch."""
    pair = (source_type, target_type)
    # Lossless numeric widening
    if pair == ("integer", "number") or pair == ("number", "integer"):
        return MismatchSeverity.LOW
    # String ↔ numeric: parse risk
    if ("string" in pair) and ({"integer", "number"} & set(pair)):
        return MismatchSeverity.HIGH
    # Boolean ↔ anything else
    if "boolean" in pair:
        return MismatchSeverity.MEDIUM
    return MismatchSeverity.MEDIUM


class StructuralDetector:
    """Stateless structural JSON schema diff detector."""

    def detect(self, source_schema: dict, target_schema: dict) -> list[Mismatch]:
        """Compare *source_schema* and *target_schema* and return mismatches."""
        source_props = source_schema.get("properties", {})
        target_props = target_schema.get("properties", {})
        source_required = set(source_schema.get("required", []))
        return self._compare_properties(source_props, target_props, source_required, "", "")

    def _compare_properties(
        self,
        source_props: dict,
        target_props: dict,
        source_required: set[str],
        source_prefix: str,
        target_prefix: str,
    ) -> list[Mismatch]:
        mismatches: list[Mismatch] = []

        source_keys = set(source_props.keys())
        target_keys = set(target_props.keys())
        common = source_keys & target_keys
        source_only = source_keys - target_keys
        target_only = target_keys - source_keys

        # --- FIELD_MISSING (in source but not target) ---
        for key in sorted(source_only):
            path = f"{source_prefix}{key}"
            severity = MismatchSeverity.HIGH if key in source_required else MismatchSeverity.MEDIUM
            mismatches.append(
                Mismatch(
                    source_path=path,
                    target_path="",
                    mismatch_type=MismatchType.FIELD_MISSING,
                    severity=severity,
                    description=f"Field '{path}' exists in source but not in target",
                )
            )

        # --- FIELD_EXTRA (in target but not source) ---
        for key in sorted(target_only):
            path = f"{target_prefix}{key}"
            mismatches.append(
                Mismatch(
                    source_path="",
                    target_path=path,
                    mismatch_type=MismatchType.FIELD_EXTRA,
                    severity=MismatchSeverity.LOW,
                    description=f"Field '{path}' exists in target but not in source",
                )
            )

        # --- Common fields: compare types ---
        for key in sorted(common):
            s_def = source_props[key]
            t_def = target_props[key]
            s_path = f"{source_prefix}{key}"
            t_path = f"{target_prefix}{key}"

            s_type = _normalize_type(s_def.get("type"), s_def.get("properties"))
            t_type = _normalize_type(t_def.get("type"), t_def.get("properties"))

            s_is_obj = s_type == "object" and "properties" in s_def
            t_is_obj = t_type == "object" and "properties" in t_def

            # Both objects → recurse
            if s_is_obj and t_is_obj:
                nested_required = set(s_def.get("required", []))
                mismatches.extend(
                    self._compare_properties(
                        s_def["properties"],
                        t_def["properties"],
                        nested_required,
                        f"{s_path}.",
                        f"{t_path}.",
                    )
                )
                continue

            # One object, other not → NESTING_MISMATCH
            if s_is_obj != t_is_obj:
                mismatches.append(
                    Mismatch(
                        source_path=s_path,
                        target_path=t_path,
                        mismatch_type=MismatchType.NESTING_MISMATCH,
                        severity=MismatchSeverity.MEDIUM,
                        description=(
                            f"Field '{key}': type is object in "
                            f"{'source' if s_is_obj else 'target'} but "
                            f"'{t_type if s_is_obj else s_type}' in "
                            f"{'target' if s_is_obj else 'source'}"
                        ),
                    )
                )
                continue

            # Array vs non-array → CARDINALITY_MISMATCH
            s_is_array = s_type == "array"
            t_is_array = t_type == "array"
            if s_is_array != t_is_array:
                mismatches.append(
                    Mismatch(
                        source_path=s_path,
                        target_path=t_path,
                        mismatch_type=MismatchType.CARDINALITY_MISMATCH,
                        severity=MismatchSeverity.MEDIUM,
                        description=(
                            f"Field '{key}': array in "
                            f"{'source' if s_is_array else 'target'} but "
                            f"'{t_type if s_is_array else s_type}' in "
                            f"{'target' if s_is_array else 'source'}"
                        ),
                    )
                )
                continue

            # Scalar type mismatch
            if s_type and t_type and s_type != t_type:
                mismatches.append(
                    Mismatch(
                        source_path=s_path,
                        target_path=t_path,
                        mismatch_type=MismatchType.TYPE_MISMATCH,
                        severity=_classify_type_severity(s_type, t_type),
                        description=f"Field '{key}': type '{s_type}' in source vs '{t_type}' in target",
                    )
                )

        return mismatches
