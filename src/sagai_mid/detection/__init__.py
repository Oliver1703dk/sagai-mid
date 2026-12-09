"""Detection module — combined structural + semantic mismatch pipeline.

Public API::

    from sagai_mid.detection import detect

    report = await detect(source_schema, target_schema, source_name, target_name, llm_client)
"""

from __future__ import annotations

import logging

from sagai_mid.detection.semantic import SemanticDetector
from sagai_mid.detection.structural import StructuralDetector
from sagai_mid.llm.client import LLMClient, LLMClientError
from sagai_mid.llm.schemas import Mismatch, MismatchReport

logger = logging.getLogger(__name__)


async def detect(
    source_schema: dict,
    target_schema: dict,
    source_name: str,
    target_name: str,
    llm_client: LLMClient,
) -> MismatchReport:
    """Run the full detection pipeline (structural + semantic) and return a merged report.

    If the LLM call fails, falls back to structural-only results with a
    logged warning (graceful degradation).
    """
    # 1. Structural pass (always succeeds — pure logic)
    structural_mismatches = StructuralDetector().detect(source_schema, target_schema)

    # 2. Semantic pass (may fail)
    semantic_mismatches: list[Mismatch] = []
    try:
        llm_result = await SemanticDetector(llm_client).detect(
            source_schema, target_schema, source_name, target_name
        )
        semantic_mismatches = llm_result.parsed.mismatches
    except LLMClientError:
        logger.warning(
            "Semantic detection failed — returning structural-only results",
            exc_info=True,
        )

    # 3. Merge
    merged = _merge_mismatches(structural_mismatches, semantic_mismatches)

    return MismatchReport(
        source_schema_name=source_name,
        target_schema_name=target_name,
        mismatches=merged,
        summary=f"Detected {len(merged)} mismatch(es) between {source_name} and {target_name}",
        compatible=len(merged) == 0,
    )


def _merge_mismatches(
    structural: list[Mismatch],
    semantic: list[Mismatch],
) -> list[Mismatch]:
    """Merge structural and semantic mismatch lists.

    Semantic findings supersede structural ones where they overlap:

    - A structural ``FIELD_MISSING`` (has ``source_path``, empty ``target_path``)
      is dropped if any semantic mismatch shares the same ``source_path``.
    - A structural ``FIELD_EXTRA`` (has ``target_path``, empty ``source_path``)
      is dropped if any semantic mismatch has a ``target_path`` that equals or
      starts with ``structural.target_path + "."``.
    - Other structural mismatches (both paths non-empty) are dropped if a
      semantic mismatch has the same ``(source_path, target_path)`` pair.

    The final list is deduplicated by ``(source_path, target_path)``, with
    semantic versions winning on conflict.
    """
    if not semantic:
        return list(structural)

    # Index semantic results for fast lookup
    sem_source_paths: set[str] = set()
    sem_target_paths: set[str] = set()
    sem_pairs: set[tuple[str, str]] = set()
    for m in semantic:
        if m.source_path:
            sem_source_paths.add(m.source_path)
        if m.target_path:
            sem_target_paths.add(m.target_path)
        sem_pairs.add((m.source_path, m.target_path))

    kept: list[Mismatch] = []
    for sm in structural:
        # FIELD_MISSING: source_path set, target_path empty
        if sm.source_path and not sm.target_path:
            if sm.source_path in sem_source_paths:
                continue  # superseded

        # FIELD_EXTRA: target_path set, source_path empty
        elif sm.target_path and not sm.source_path:
            if _target_superseded(sm.target_path, sem_target_paths):
                continue  # superseded

        # Both paths set: superseded if exact pair match
        elif (sm.source_path, sm.target_path) in sem_pairs:
            continue  # superseded

        kept.append(sm)

    # Add all semantic mismatches, then deduplicate by (source_path, target_path)
    merged = kept + list(semantic)
    seen: set[tuple[str, str]] = set()
    result: list[Mismatch] = []
    # Walk in reverse so semantic (appended last) wins on duplicate
    for m in reversed(merged):
        key = (m.source_path, m.target_path)
        if key not in seen:
            seen.add(key)
            result.append(m)
    result.reverse()
    return result


def _target_superseded(structural_target: str, semantic_targets: set[str]) -> bool:
    """Check if a structural FIELD_EXTRA target is superseded by semantic results.

    Matches exact path or any semantic target that starts with the
    structural path + ``"."``. For example, structural ``"location"`` is
    superseded by semantic ``"location.name"``.
    """
    if structural_target in semantic_targets:
        return True
    prefix = structural_target + "."
    return any(t.startswith(prefix) for t in semantic_targets)
