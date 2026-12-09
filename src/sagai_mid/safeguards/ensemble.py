"""Ensemble voting — run N LLM calls and take majority vote on field mappings."""

from __future__ import annotations

import asyncio
import logging
from collections import Counter
from statistics import mean

from pydantic import BaseModel, Field

from sagai_mid.config import Settings, get_settings
from sagai_mid.llm.client import LLMClient, LLMClientError
from sagai_mid.llm.schemas import (
    FieldMapping,
    LLMResult,
    MismatchReport,
    SchemaMapping,
    TokenUsage,
    TransformType,
)
from sagai_mid.resolution import _merge_usage
from sagai_mid.resolution.direct import DirectResolver

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------


class EnsembleResult(BaseModel):
    """Outcome of ensemble voting."""

    schema_mapping: SchemaMapping
    consensus_scores: dict[str, float] = Field(default_factory=dict)
    low_consensus_fields: list[str] = Field(default_factory=list)
    total_usage: TokenUsage = Field(default_factory=TokenUsage)
    runs_completed: int = 0


# ---------------------------------------------------------------------------
# Voter
# ---------------------------------------------------------------------------


class EnsembleVoter:
    """Run the same mapping prompt N times and merge via majority vote."""

    def __init__(self, llm_client: LLMClient, settings: Settings | None = None) -> None:
        self._llm = llm_client
        self._settings = settings or get_settings()

    async def vote(
        self,
        source_schema: dict,
        target_schema: dict,
        mismatch_report: MismatchReport,
        *,
        num_runs: int | None = None,
        consensus_threshold: float = 0.5,
    ) -> EnsembleResult:
        """Run N parallel LLM calls and return majority-voted ``SchemaMapping``."""
        n = num_runs or self._settings.ensemble_runs

        content = DirectResolver._build_mapping_content(
            source_schema, target_schema, mismatch_report
        )

        # Launch N calls concurrently
        tasks = [
            self._llm.parse(SchemaMapping, "generate_mapping.txt", content, temperature=0.2)
            for _ in range(n)
        ]
        raw_results = await asyncio.gather(*tasks, return_exceptions=True)

        # Separate successes from failures
        successes: list[LLMResult] = []
        last_error: Exception | None = None
        for r in raw_results:
            if isinstance(r, BaseException):
                last_error = r if isinstance(r, Exception) else Exception(str(r))
                logger.warning("Ensemble run failed: %s", r)
            else:
                successes.append(r)

        if len(successes) < 2:
            if last_error:
                raise LLMClientError(f"Ensemble failed: {last_error}") from last_error
            raise LLMClientError("Ensemble failed: fewer than 2 runs succeeded")

        runs_completed = len(successes)

        # Accumulate token usage
        total_usage = TokenUsage()
        for s in successes:
            total_usage = _merge_usage(total_usage, s.usage)

        # Tally votes
        mappings: list[SchemaMapping] = [s.parsed for s in successes]  # type: ignore[misc]
        pair_votes: Counter[tuple[str, str]] = Counter()
        pair_transform_types: dict[tuple[str, str], list[TransformType]] = {}
        pair_expressions: dict[tuple[str, str], list[str]] = {}
        pair_confidences: dict[tuple[str, str], list[float]] = {}

        for mapping in mappings:
            for fm in mapping.field_mappings:
                key = (fm.source_field, fm.target_field)
                pair_votes[key] += 1
                pair_transform_types.setdefault(key, []).append(fm.transform_type)
                pair_expressions.setdefault(key, []).append(fm.transform_expression)
                pair_confidences.setdefault(key, []).append(fm.confidence)

        # Majority vote
        winning_mappings: list[FieldMapping] = []
        consensus_scores: dict[str, float] = {}
        low_consensus_fields: list[str] = []

        for pair, count in pair_votes.items():
            score = count / runs_completed
            label = f"{pair[0]}->{pair[1]}"

            if score > consensus_threshold:
                # Mode for transform_type and expression
                transform_type = Counter(pair_transform_types[pair]).most_common(1)[0][0]
                expression = Counter(pair_expressions[pair]).most_common(1)[0][0]
                confidence = round(mean(pair_confidences[pair]), 2)

                winning_mappings.append(
                    FieldMapping(
                        source_field=pair[0],
                        target_field=pair[1],
                        transform_type=transform_type,
                        transform_expression=expression,
                        confidence=confidence,
                    )
                )
                consensus_scores[label] = round(score, 2)
            else:
                low_consensus_fields.append(label)

        # Build merged SchemaMapping
        first = mappings[0]
        unmapped_src: set[str] = set()
        unmapped_tgt: set[str] = set()
        for m in mappings:
            unmapped_src.update(m.unmapped_source_fields)
            unmapped_tgt.update(m.unmapped_target_fields)

        merged = SchemaMapping(
            source_schema_name=first.source_schema_name,
            target_schema_name=first.target_schema_name,
            field_mappings=winning_mappings,
            unmapped_source_fields=sorted(unmapped_src),
            unmapped_target_fields=sorted(unmapped_tgt),
            notes=f"Ensemble vote ({runs_completed} runs, threshold={consensus_threshold})",
        )

        return EnsembleResult(
            schema_mapping=merged,
            consensus_scores=consensus_scores,
            low_consensus_fields=low_consensus_fields,
            total_usage=total_usage,
            runs_completed=runs_completed,
        )
