"""DIRECT resolution strategy — two-step LLM approach (mapping + transform)."""

from __future__ import annotations

import json
import logging

from sagai_mid.llm.client import LLMClient
from sagai_mid.llm.schemas import (
    LLMResult,
    MismatchReport,
    SchemaMapping,
    TransformedData,
)

logger = logging.getLogger(__name__)


class DirectResolver:
    """Resolve schema mismatches via per-request LLM data transformation.

    Two-step approach:
    1. ``generate_mapping()`` — LLM produces a ``SchemaMapping`` (cacheable)
    2. ``transform_data()`` — LLM transforms actual data using the mapping
    """

    def __init__(self, llm_client: LLMClient) -> None:
        self._llm = llm_client

    async def generate_mapping(
        self,
        source_schema: dict,
        target_schema: dict,
        mismatch_report: MismatchReport,
    ) -> LLMResult:
        """Ask the LLM to produce a field-level ``SchemaMapping``."""
        content = self._build_mapping_content(source_schema, target_schema, mismatch_report)
        return await self._llm.parse(
            model_class=SchemaMapping,
            system_prompt_file="generate_mapping.txt",
            user_content=content,
            temperature=0.0,
        )

    async def transform_data(
        self,
        source_data: dict,
        source_schema: dict,
        target_schema: dict,
        mismatch_report: MismatchReport,
        schema_mapping: SchemaMapping,
    ) -> LLMResult:
        """Ask the LLM to transform *source_data* using the mapping."""
        content = self._build_transform_content(
            source_data, source_schema, target_schema, mismatch_report, schema_mapping
        )
        return await self._llm.parse(
            model_class=TransformedData,
            system_prompt_file="transform_data.txt",
            user_content=content,
            temperature=0.0,
        )

    # -- content builders ----------------------------------------------------

    @staticmethod
    def _build_mapping_content(
        source_schema: dict,
        target_schema: dict,
        mismatch_report: MismatchReport,
    ) -> str:
        return json.dumps(
            {
                "source_schema_name": mismatch_report.source_schema_name,
                "source_schema": source_schema,
                "target_schema_name": mismatch_report.target_schema_name,
                "target_schema": target_schema,
                "mismatch_report": mismatch_report.model_dump(mode="json"),
            },
            indent=2,
        )

    @staticmethod
    def _build_transform_content(
        source_data: dict,
        source_schema: dict,
        target_schema: dict,
        mismatch_report: MismatchReport,
        schema_mapping: SchemaMapping,
    ) -> str:
        return json.dumps(
            {
                "source_data": source_data,
                "source_schema": source_schema,
                "target_schema": target_schema,
                "mismatch_report": mismatch_report.model_dump(mode="json"),
                "schema_mapping": schema_mapping.model_dump(mode="json"),
            },
            indent=2,
        )
