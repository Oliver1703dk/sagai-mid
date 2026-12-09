"""Safeguard layer — validate, ensemble-retry, and fallback.

Pipeline flow::

    validator rejects → ensemble retry → fallback if still failing

Public API::

    from sagai_mid.safeguards import safeguard, SafeguardMethod

    result = await safeguard(
        transformed_data, source_data,
        source_schema, target_schema,
        mismatch_report, llm_client,
    )
"""

from __future__ import annotations

import json
import logging
from enum import StrEnum

from pydantic import BaseModel, Field

from sagai_mid.config import Settings, get_settings
from sagai_mid.llm.client import LLMClient, LLMClientError
from sagai_mid.llm.schemas import MismatchReport, TokenUsage
from sagai_mid.llm.schemas import SchemaMapping as _SchemaMapping
from sagai_mid.resolution import _merge_usage
from sagai_mid.resolution.direct import DirectResolver
from sagai_mid.safeguards.ensemble import EnsembleResult, EnsembleVoter
from sagai_mid.safeguards.fallback import FallbackResult, FallbackTransformer
from sagai_mid.safeguards.validator import ValidationResult, validate_data, validate_mapping

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Public types
# ---------------------------------------------------------------------------


class SafeguardMethod(StrEnum):
    PASS_THROUGH = "PASS_THROUGH"
    ENSEMBLE = "ENSEMBLE"
    FALLBACK = "FALLBACK"


class SafeguardResult(BaseModel):
    """Outcome of the safeguard pipeline."""

    data: dict  # type: ignore[type-arg]
    method: SafeguardMethod
    validation_result: ValidationResult
    ensemble_result: EnsembleResult | None = None
    fallback_result: FallbackResult | None = None
    total_usage: TokenUsage = Field(default_factory=TokenUsage)


# ---------------------------------------------------------------------------
# Pipeline
# ---------------------------------------------------------------------------


async def safeguard(
    transformed_data: dict,
    source_data: dict,
    source_schema: dict,
    target_schema: dict,
    mismatch_report: MismatchReport,
    llm_client: LLMClient,
    settings: Settings | None = None,
    schema_mapping: _SchemaMapping | None = None,
) -> SafeguardResult:
    """Run the safeguard pipeline: validate → confidence check → ensemble → fallback."""
    cfg = settings or get_settings()

    # 1. Validate original transformed data
    vr = validate_data(transformed_data, target_schema)
    if vr.valid:
        # 1b. Confidence check — low-confidence fields trigger ensemble
        if schema_mapping is not None:
            mapping_vr = validate_mapping(
                schema_mapping,
                target_schema,
                min_confidence=cfg.safeguard_confidence_threshold,
            )
            if mapping_vr.warnings:
                logger.info(
                    "Low-confidence fields detected (%d warnings), triggering ensemble",
                    len(mapping_vr.warnings),
                )
            else:
                return SafeguardResult(
                    data=transformed_data,
                    method=SafeguardMethod.PASS_THROUGH,
                    validation_result=vr,
                )
        else:
            return SafeguardResult(
                data=transformed_data,
                method=SafeguardMethod.PASS_THROUGH,
                validation_result=vr,
            )

    logger.info("Validation failed (%d errors), trying ensemble", len(vr.errors))

    # 2. Ensemble voting + re-transform
    total_usage = TokenUsage()
    ensemble_result: EnsembleResult | None = None

    try:
        voter = EnsembleVoter(llm_client, cfg)
        ensemble_result = await voter.vote(source_schema, target_schema, mismatch_report)
        total_usage = _merge_usage(total_usage, ensemble_result.total_usage)

        # Re-transform with the voted mapping
        direct = DirectResolver(llm_client)
        transform_llm_result = await direct.transform_data(
            source_data,
            source_schema,
            target_schema,
            mismatch_report,
            ensemble_result.schema_mapping,
        )
        total_usage = _merge_usage(total_usage, transform_llm_result.usage)
        ensemble_data = json.loads(transform_llm_result.parsed.data)

        # Validate ensemble output
        ensemble_vr = validate_data(ensemble_data, target_schema)
        if ensemble_vr.valid:
            return SafeguardResult(
                data=ensemble_data,
                method=SafeguardMethod.ENSEMBLE,
                validation_result=ensemble_vr,
                ensemble_result=ensemble_result,
                total_usage=total_usage,
            )

        logger.info("Ensemble output still invalid, falling back to rules")

    except LLMClientError as exc:
        logger.warning("Ensemble failed (%s), skipping to fallback", exc)

    # 3. Fallback (deterministic, no LLM)
    fallback = FallbackTransformer()
    fallback_result = fallback.transform(source_data, mismatch_report, source_schema, target_schema)
    fallback_vr = validate_data(fallback_result.data, target_schema)

    return SafeguardResult(
        data=fallback_result.data,
        method=SafeguardMethod.FALLBACK,
        validation_result=fallback_vr,
        ensemble_result=ensemble_result,
        fallback_result=fallback_result,
        total_usage=total_usage,
    )
