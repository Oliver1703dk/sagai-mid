"""LLM-powered semantic mismatch detector.

Catches naming and unit mismatches that the structural detector cannot
identify (e.g. ``city`` → ``location.name``, Celsius → Fahrenheit).
"""

from __future__ import annotations

import json

from sagai_mid.llm.client import LLMClient
from sagai_mid.llm.schemas import LLMResult, MismatchReport


class SemanticDetector:
    """Detect semantic schema mismatches via an LLM call."""

    def __init__(self, llm_client: LLMClient) -> None:
        self._llm_client = llm_client

    async def detect(
        self,
        source_schema: dict,
        target_schema: dict,
        source_name: str,
        target_name: str,
    ) -> LLMResult:
        """Analyse *source_schema* and *target_schema* for semantic mismatches.

        Returns the full :class:`LLMResult` so the caller has access to token
        usage for monitoring.
        """
        user_content = self._build_user_content(
            source_schema, target_schema, source_name, target_name
        )
        return await self._llm_client.parse(
            model_class=MismatchReport,
            system_prompt_file="detect_mismatch.txt",
            user_content=user_content,
            temperature=0.0,
        )

    @staticmethod
    def _build_user_content(
        source_schema: dict,
        target_schema: dict,
        source_name: str,
        target_name: str,
    ) -> str:
        """Build the JSON user content for the LLM prompt."""
        return json.dumps(
            {
                "source_schema_name": source_name,
                "source_schema": source_schema,
                "target_schema_name": target_name,
                "target_schema": target_schema,
            },
            indent=2,
        )
