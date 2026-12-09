"""Pydantic models for benchmark configuration, results, and reports."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, Field

from sagai_mid.llm.schemas import TokenUsage
from sagai_mid.resolution import ResolutionStrategy
from sagai_mid.safeguards import SafeguardMethod

# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------


class BenchmarkMode(StrEnum):
    """Whether safeguards are included in the pipeline run."""

    WITH_SAFEGUARDS = "WITH_SAFEGUARDS"
    WITHOUT_SAFEGUARDS = "WITHOUT_SAFEGUARDS"


# ---------------------------------------------------------------------------
# Per-run metrics
# ---------------------------------------------------------------------------


class CorrectnessMetrics(BaseModel):
    """Correctness metrics for a single benchmark run."""

    exact_match: bool = False
    field_precision: float = 0.0
    field_recall: float = 0.0
    field_f1: float = 0.0
    value_accuracy: float = 0.0
    detection_precision: float = 0.0
    detection_recall: float = 0.0


class PerformanceMetrics(BaseModel):
    """Performance metrics for a single benchmark run."""

    detect_latency_ms: float = 0.0
    resolve_latency_ms: float = 0.0
    safeguard_latency_ms: float = 0.0
    total_latency_ms: float = 0.0
    detect_tokens: TokenUsage = Field(default_factory=TokenUsage)
    resolve_tokens: TokenUsage = Field(default_factory=TokenUsage)
    safeguard_tokens: TokenUsage = Field(default_factory=TokenUsage)
    total_tokens: TokenUsage = Field(default_factory=TokenUsage)
    cache_hit: bool = False


# ---------------------------------------------------------------------------
# Single run + aggregation
# ---------------------------------------------------------------------------


class SingleRunResult(BaseModel):
    """Result of executing one scenario once."""

    scenario_id: str
    run_index: int
    strategy: ResolutionStrategy
    mode: BenchmarkMode
    correctness: CorrectnessMetrics = Field(default_factory=CorrectnessMetrics)
    performance: PerformanceMetrics = Field(default_factory=PerformanceMetrics)
    safeguard_method: SafeguardMethod | None = None
    error: str | None = None
    transformed_data: dict | None = None  # type: ignore[type-arg]
    detected_mismatches: list[dict] | None = None  # type: ignore[type-arg]


class ScenarioSummary(BaseModel):
    """Aggregated metrics across N runs of one (scenario, strategy, mode) combination."""

    scenario_id: str
    strategy: ResolutionStrategy
    mode: BenchmarkMode
    pass_at_1: float = 0.0
    mean_f1: float = 0.0
    std_f1: float = 0.0
    mean_value_accuracy: float = 0.0
    mean_latency_ms: float = 0.0
    std_latency_ms: float = 0.0
    p50_latency_ms: float = 0.0
    p95_latency_ms: float = 0.0
    mean_detect_latency_ms: float = 0.0
    mean_resolve_latency_ms: float = 0.0
    mean_safeguard_latency_ms: float = 0.0
    mean_total_tokens: float = 0.0
    fallback_trigger_rate: float = 0.0
    ensemble_trigger_rate: float = 0.0
    mean_detection_precision: float = 0.0
    mean_detection_recall: float = 0.0
    cache_hit_rate: float = 0.0
    runs: list[SingleRunResult] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Configuration + report
# ---------------------------------------------------------------------------


class BenchmarkConfig(BaseModel):
    """Controls benchmark execution parameters."""

    num_runs: int = 3
    strategies: list[ResolutionStrategy] = Field(
        default_factory=lambda: [ResolutionStrategy.DIRECT, ResolutionStrategy.CODEGEN]
    )
    modes: list[BenchmarkMode] = Field(
        default_factory=lambda: [BenchmarkMode.WITH_SAFEGUARDS, BenchmarkMode.WITHOUT_SAFEGUARDS]
    )
    scenario_ids: list[str] | None = None  # None = all 10
    openai_model: str = "gpt-4o"
    openai_base_url: str | None = None
    provider: str = "openai"
    temperature: float = 0.0
    reasoning_effort: str = "low"
    timeout: float = 30.0
    value_tolerance: float = 0.01
    cache_between_runs: bool = False
    output_dir: str = "results"
    delay_between_runs: float = 1.0


class BenchmarkReport(BaseModel):
    """Top-level benchmark report containing all scenario summaries."""

    config: BenchmarkConfig
    started_at: datetime
    finished_at: datetime
    model: str = "gpt-4o"
    provider: str = "openai"
    scenario_summaries: list[ScenarioSummary] = Field(default_factory=list)
    total_tokens_consumed: int = 0
    total_cost_usd: float = 0.0
