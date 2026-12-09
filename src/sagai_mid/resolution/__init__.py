"""Resolution module — transform source data to match a target schema.

Public API::

    from sagai_mid.resolution import resolve, ResolutionStrategy

    result = await resolve(
        source_schema, target_schema, source_data,
        mismatch_report, ResolutionStrategy.DIRECT, llm_client, cache,
    )
"""

from __future__ import annotations

import json
import logging
from enum import StrEnum

from pydantic import BaseModel, Field

from sagai_mid.llm.client import LLMClient
from sagai_mid.llm.schemas import AdapterCode, MismatchReport, SchemaMapping, TokenUsage
from sagai_mid.resolution.cache import MappingCache
from sagai_mid.resolution.codegen import CodegenResolver
from sagai_mid.resolution.direct import DirectResolver

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Public types
# ---------------------------------------------------------------------------


class ResolutionStrategy(StrEnum):
    """Which strategy to use for resolving schema mismatches."""

    DIRECT = "DIRECT"
    CODEGEN = "CODEGEN"


class ResolutionResult(BaseModel):
    """Outcome of a ``resolve()`` call."""

    transformed_data: dict  # type: ignore[type-arg]
    strategy: ResolutionStrategy
    schema_mapping: SchemaMapping | None = None
    adapter_code: AdapterCode | None = None
    cache_hit: bool = False
    total_usage: TokenUsage = Field(default_factory=TokenUsage)


# ---------------------------------------------------------------------------
# Pipeline entry point
# ---------------------------------------------------------------------------


async def resolve(
    source_schema: dict,
    target_schema: dict,
    source_data: dict,
    mismatch_report: MismatchReport,
    strategy: ResolutionStrategy,
    llm_client: LLMClient,
    cache: MappingCache,
) -> ResolutionResult:
    """Run the resolution pipeline and return transformed data.

    Delegates to DIRECT or CODEGEN sub-flows depending on *strategy*.
    """
    if strategy == ResolutionStrategy.DIRECT:
        return await _resolve_direct(
            source_schema, target_schema, source_data, mismatch_report, llm_client, cache
        )
    return await _resolve_codegen(
        source_schema, target_schema, source_data, mismatch_report, llm_client, cache
    )


# ---------------------------------------------------------------------------
# DIRECT flow
# ---------------------------------------------------------------------------


async def _resolve_direct(
    source_schema: dict,
    target_schema: dict,
    source_data: dict,
    mismatch_report: MismatchReport,
    llm_client: LLMClient,
    cache: MappingCache,
) -> ResolutionResult:
    direct = DirectResolver(llm_client)
    usage = TokenUsage()
    cache_hit = False

    # 1. Get or generate SchemaMapping
    cached = cache.get(source_schema, target_schema)
    if cached and cached.schema_mapping:
        schema_mapping = cached.schema_mapping
        cache_hit = True
    else:
        mapping_result = await direct.generate_mapping(
            source_schema, target_schema, mismatch_report
        )
        schema_mapping = mapping_result.parsed
        usage = _merge_usage(usage, mapping_result.usage)
        cache.put(source_schema, target_schema, schema_mapping=schema_mapping)

    # 2. Transform data (always per-request)
    transform_result = await direct.transform_data(
        source_data, source_schema, target_schema, mismatch_report, schema_mapping
    )
    usage = _merge_usage(usage, transform_result.usage)

    return ResolutionResult(
        transformed_data=json.loads(transform_result.parsed.data),
        strategy=ResolutionStrategy.DIRECT,
        schema_mapping=schema_mapping,
        cache_hit=cache_hit,
        total_usage=usage,
    )


# ---------------------------------------------------------------------------
# CODEGEN flow
# ---------------------------------------------------------------------------


async def _resolve_codegen(
    source_schema: dict,
    target_schema: dict,
    source_data: dict,
    mismatch_report: MismatchReport,
    llm_client: LLMClient,
    cache: MappingCache,
) -> ResolutionResult:
    usage = TokenUsage()

    # 1. Check cache for compiled function
    cached = cache.get(source_schema, target_schema)
    if cached and cached.compiled_function:
        func = cached.compiled_function
        result_data = CodegenResolver.execute_adapter(func, source_data)
        return ResolutionResult(
            transformed_data=result_data,
            strategy=ResolutionStrategy.CODEGEN,
            schema_mapping=cached.schema_mapping,
            adapter_code=cached.adapter_code,
            cache_hit=True,
            total_usage=usage,
        )

    # 2. Get or generate SchemaMapping
    direct = DirectResolver(llm_client)
    if cached and cached.schema_mapping:
        schema_mapping = cached.schema_mapping
    else:
        mapping_result = await direct.generate_mapping(
            source_schema, target_schema, mismatch_report
        )
        schema_mapping = mapping_result.parsed
        usage = _merge_usage(usage, mapping_result.usage)

    # 3. Generate adapter code
    codegen = CodegenResolver(llm_client)
    adapter_result = await codegen.generate_adapter(source_schema, target_schema, schema_mapping)
    adapter_code = adapter_result.parsed
    usage = _merge_usage(usage, adapter_result.usage)

    # 4. Compile and cache
    func = CodegenResolver.compile_adapter(adapter_code)
    cache.put(
        source_schema,
        target_schema,
        schema_mapping=schema_mapping,
        adapter_code=adapter_code,
        compiled_function=func,
    )

    # 5. Execute
    result_data = CodegenResolver.execute_adapter(func, source_data)

    return ResolutionResult(
        transformed_data=result_data,
        strategy=ResolutionStrategy.CODEGEN,
        schema_mapping=schema_mapping,
        adapter_code=adapter_code,
        cache_hit=False,
        total_usage=usage,
    )


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _merge_usage(a: TokenUsage, b: TokenUsage) -> TokenUsage:
    """Sum two ``TokenUsage`` instances."""
    return TokenUsage(
        prompt_tokens=a.prompt_tokens + b.prompt_tokens,
        completion_tokens=a.completion_tokens + b.completion_tokens,
        total_tokens=a.total_tokens + b.total_tokens,
    )
